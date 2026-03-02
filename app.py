"""
Voice Scheduling Agent — Application Entry Point
==================================================
Thin assembler that wires together routers, middleware, WebSocket,
and static file serving.  All business logic lives in the api/ layer.

Architecture:
    app.py  →  api/routers/*      (REST endpoints)
            →  api/websocket/*    (real-time WS handler)
            →  api/middleware/*   (logging, errors, rate-limiting)
            →  api/dependencies   (DI for agent, settings, services)
            →  api/schemas/*      (Pydantic request/response models)
"""

import logging
from pathlib import Path

import uvicorn
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

# ─── Logging ─────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.resolve()


# ─── Application Factory ────────────────────────────────────────

def create_app() -> FastAPI:
    """
    Application factory — builds and returns the FastAPI instance.
    Using a factory makes testing and scaling easier (e.g. gunicorn workers).
    """
    application = FastAPI(
        title="Voice Scheduling Agent",
        description="Agentic AI voice scheduling assistant with ReAct reasoning",
        version="2.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # ── Middleware (order matters — outermost wraps first) ─────
    from api.middleware.error_handler import ErrorHandlerMiddleware
    from api.middleware.logging_middleware import RequestLoggingMiddleware
    from api.middleware.rate_limiter import RateLimiterMiddleware

    application.add_middleware(ErrorHandlerMiddleware)
    application.add_middleware(RequestLoggingMiddleware)
    application.add_middleware(RateLimiterMiddleware, requests_per_minute=120, burst=20)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routers ───────────────────────────────────────────────
    from api.routers.chat import router as chat_router
    from api.routers.voice import router as voice_router
    from api.routers.calendar import router as calendar_router
    from api.routers.agent import router as agent_router

    application.include_router(chat_router)
    application.include_router(voice_router)
    application.include_router(calendar_router)
    application.include_router(agent_router)

    # ── WebSocket ─────────────────────────────────────────────
    from api.websocket.manager import manager
    from api.websocket.handler import WebSocketHandler
    from api.dependencies import get_agent, get_app_settings

    @application.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket):
        agent = await get_agent()
        settings = get_app_settings()
        handler = WebSocketHandler(manager, agent, settings)
        await handler.handle_connection(websocket)

    # ── Startup ───────────────────────────────────────────────
    @application.on_event("startup")
    async def startup():
        logger.info("🚀 Starting Voice Scheduling Agent...")
        try:
            agent = await get_agent()
            logger.info(f"✅ Agent ready — {len(agent.registry.list_tools())} tools registered")
        except Exception as e:
            logger.error(f"⚠️  Agent init failed: {e}")

    # ── Static Files & SPA ────────────────────────────────────
    static_dir = PROJECT_ROOT / "static"
    if static_dir.exists():
        application.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @application.get("/", include_in_schema=False)
    async def serve_spa():
        index = static_dir / "index.html"
        if index.exists():
            return HTMLResponse(index.read_text(encoding="utf-8"))
        return HTMLResponse(
            "<h1>Voice Scheduling Agent API</h1>"
            '<p>Frontend not found. Visit <a href="/docs">/docs</a> for API docs.</p>'
        )

    return application


# ─── Create the app instance ─────────────────────────────────────

app = create_app()

# ─── Entry Point ─────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
