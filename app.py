"""
Voice Scheduling Agent — FastAPI Backend
==========================================
Production-grade FastAPI backend with WebSocket real-time communication,
REST API endpoints, and static frontend serving.
"""

import asyncio
import base64
import json
import logging
import os
import sys
import uuid
import wave
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

# ─── Setup ───────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.resolve()

from agents.scheduling_agent import SchedulingAgent
from config.settings import get_settings

settings = get_settings()
agent = SchedulingAgent(settings=settings)

# ─── FastAPI App ─────────────────────────────────────────────────

app = FastAPI(
    title="Voice Scheduling Agent",
    description="Agentic AI voice scheduling assistant with ReAct reasoning",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── WebSocket Connection Manager ───────────────────────────────

class ConnectionManager:
    """Manages WebSocket connections with heartbeat."""

    def __init__(self):
        self.active: Dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket) -> str:
        await websocket.accept()
        cid = str(uuid.uuid4())[:8]
        self.active[cid] = websocket
        logger.info(f"WS connected: {cid} (total: {len(self.active)})")
        return cid

    def disconnect(self, cid: str):
        self.active.pop(cid, None)
        logger.info(f"WS disconnected: {cid} (remaining: {len(self.active)})")

    async def send(self, cid: str, data: dict):
        ws = self.active.get(cid)
        if ws:
            try:
                await ws.send_text(json.dumps(data))
            except Exception:
                self.disconnect(cid)

    async def broadcast(self, data: dict):
        dead = []
        for cid, ws in self.active.items():
            try:
                await ws.send_text(json.dumps(data))
            except Exception:
                dead.append(cid)
        for cid in dead:
            self.disconnect(cid)


manager = ConnectionManager()


# ─── Startup ─────────────────────────────────────────────────────

@app.on_event("startup")
async def startup():
    """Initialize the agent on server start."""
    logger.info("Initializing Voice Scheduling Agent...")
    try:
        result = await agent.initialize()
        logger.info(f"Agent init: {result}")
    except Exception as e:
        logger.error(f"Agent init failed: {e}")


# ─── REST API Endpoints ─────────────────────────────────────────

@app.get("/api/health")
async def health():
    return {
        "status": "healthy",
        "initialized": agent._initialized,
        "tools": agent.registry.list_tools() if agent._initialized else [],
        "timestamp": datetime.now().isoformat(),
    }


@app.post("/api/chat")
async def chat_endpoint(payload: dict):
    message = payload.get("message", "").strip()
    if not message:
        raise HTTPException(400, "Message is required")

    if not agent._initialized:
        await agent.initialize()

    result = await agent.process_text(message)
    return {
        "response": result.get("response", ""),
        "reasoning_chain": result.get("reasoning_chain", []),
        "success": result.get("success", True),
        "steps": result.get("steps", 0),
        "execution_time_ms": result.get("execution_time_ms", 0),
    }


@app.post("/api/voice")
async def voice_endpoint(audio: UploadFile = File(...)):
    if not agent._initialized:
        await agent.initialize()

    output_dir = settings.output_dir
    os.makedirs(output_dir, exist_ok=True)
    audio_path = os.path.join(output_dir, f"upload_{datetime.now().strftime('%Y%m%d_%H%M%S')}.wav")

    content = await audio.read()
    with open(audio_path, "wb") as f:
        f.write(content)

    result = await agent.process_voice(audio_path)
    return {
        "transcription": result.get("transcription", ""),
        "response": result.get("response", ""),
        "reasoning_chain": result.get("reasoning_chain", []),
        "audio_url": f"/api/audio/{Path(result.get('audio_path', '')).name}" if result.get("audio_path") else None,
    }


@app.get("/api/audio/{filename}")
async def serve_audio(filename: str):
    path = Path(settings.output_dir) / filename
    if path.exists():
        return FileResponse(path, media_type="audio/wav")
    raise HTTPException(404, "Audio file not found")


@app.get("/api/events")
async def list_events(days: int = 7):
    if not agent._initialized:
        await agent.initialize()
    try:
        now = datetime.now()
        end = now + timedelta(days=days)
        events = agent.calendar_service.list_events(
            start_date=now.isoformat(),
            end_date=end.isoformat(),
            max_results=50,
        )
        return {"events": events if isinstance(events, list) else []}
    except Exception as e:
        logger.error(f"Failed to list events: {e}")
        return {"events": [], "error": str(e)}


@app.post("/api/events")
async def create_event(payload: dict):
    if not agent._initialized:
        await agent.initialize()
    try:
        result = agent.calendar_service.schedule_meeting(
            title=payload.get("title", "New Event"),
            start_datetime=payload.get("start"),
            end_datetime=payload.get("end"),
            description=payload.get("description", ""),
            location=payload.get("location", ""),
        )
        return {"event": result, "success": True}
    except Exception as e:
        raise HTTPException(500, str(e))


@app.delete("/api/events/{event_id}")
async def delete_event(event_id: str):
    if not agent._initialized:
        await agent.initialize()
    try:
        result = agent.calendar_service.cancel_event(event_id=event_id)
        return {"result": result, "success": True}
    except Exception as e:
        raise HTTPException(500, str(e))


@app.get("/api/agent/status")
async def agent_status():
    if not agent._initialized:
        return {"initialized": False}
    return {
        "initialized": True,
        "state": agent.state.value if hasattr(agent, "state") else "idle",
        "tools": agent.registry.list_tools_with_descriptions(),
        "memory": {
            "conversation_count": len(agent.memory.short_term),
            "long_term_count": len(agent.memory.long_term),
            "preferences": dict(agent.memory.user_preferences),
        },
        "model": agent.model,
    }


@app.get("/api/agent/memory")
async def agent_memory():
    if not agent._initialized:
        return {"error": "Agent not initialized"}
    return {
        "short_term": list(agent.memory.short_term)[-10:],
        "long_term_count": len(agent.memory.long_term),
        "preferences": dict(agent.memory.user_preferences),
        "working": dict(agent.memory.working),
    }


# ─── WebSocket Endpoint ─────────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """
    Real-time WebSocket for voice and chat.
    Protocol uses JSON messages with a 'type' field.
    """
    cid = await manager.connect(websocket)

    if not agent._initialized:
        await agent.initialize()

    await manager.send(cid, {
        "type": "connected",
        "id": cid,
        "tools": agent.registry.list_tools(),
        "model": agent.model,
    })

    audio_buffer = bytearray()
    audio_sample_rate = 16000

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await manager.send(cid, {"type": "error", "message": "Invalid JSON"})
                continue

            msg_type = msg.get("type", "")

            if msg_type == "ping":
                await manager.send(cid, {"type": "pong"})

            elif msg_type == "text_message":
                content = msg.get("content", "").strip()
                if not content:
                    continue

                await manager.send(cid, {
                    "type": "agent_thinking",
                    "step": "Processing your message...",
                    "progress": 1,
                    "total": 3,
                })

                try:
                    result = await agent.process_text(content)
                    response = result.get("response", "")
                    reasoning = result.get("reasoning_chain", [])

                    for i, step in enumerate(reasoning):
                        await manager.send(cid, {
                            "type": "agent_thinking",
                            "step": step.get("thought", ""),
                            "state": step.get("state", ""),
                            "action": step.get("action"),
                            "progress": i + 1,
                            "total": len(reasoning),
                        })

                    chunk_size = 60
                    for i in range(0, len(response), chunk_size):
                        chunk = response[i:i + chunk_size]
                        done = (i + chunk_size) >= len(response)
                        await manager.send(cid, {
                            "type": "agent_response",
                            "text": chunk,
                            "done": done,
                        })
                        if not done:
                            await asyncio.sleep(0.02)

                    try:
                        events = agent.calendar_service.list_events(max_results=20)
                        await manager.send(cid, {
                            "type": "calendar_update",
                            "events": events if isinstance(events, list) else [],
                        })
                    except Exception:
                        pass

                except Exception as e:
                    logger.error(f"Agent error: {e}")
                    await manager.send(cid, {"type": "error", "message": str(e)})

            elif msg_type == "voice_start":
                audio_buffer = bytearray()
                audio_sample_rate = msg.get("sampleRate", 16000)
                await manager.send(cid, {"type": "voice_ack", "status": "recording"})

            elif msg_type == "voice_chunk":
                data = msg.get("data", "")
                if data:
                    try:
                        audio_buffer.extend(base64.b64decode(data))
                    except Exception:
                        pass

            elif msg_type == "voice_end":
                if not audio_buffer:
                    await manager.send(cid, {"type": "error", "message": "No audio data received"})
                    continue

                await manager.send(cid, {
                    "type": "agent_thinking",
                    "step": "Transcribing audio...",
                    "progress": 1,
                    "total": 4,
                })

                output_dir = settings.output_dir
                os.makedirs(output_dir, exist_ok=True)
                audio_path = os.path.join(output_dir, f"ws_{cid}_{datetime.now().strftime('%H%M%S')}.wav")

                try:
                    with wave.open(audio_path, "wb") as wf:
                        wf.setnchannels(1)
                        wf.setsampwidth(2)
                        wf.setframerate(audio_sample_rate)
                        wf.writeframes(bytes(audio_buffer))

                    result = await agent.process_voice(audio_path)
                    transcription = result.get("transcription", "")
                    response = result.get("response", "")
                    reasoning = result.get("reasoning_chain", [])

                    await manager.send(cid, {"type": "transcript_final", "text": transcription})

                    for i, step in enumerate(reasoning):
                        await manager.send(cid, {
                            "type": "agent_thinking",
                            "step": step.get("thought", ""),
                            "state": step.get("state", ""),
                            "progress": i + 1,
                            "total": len(reasoning),
                        })

                    chunk_size = 60
                    for i in range(0, len(response), chunk_size):
                        chunk = response[i:i + chunk_size]
                        done = (i + chunk_size) >= len(response)
                        await manager.send(cid, {
                            "type": "agent_response",
                            "text": chunk,
                            "done": done,
                        })
                        if not done:
                            await asyncio.sleep(0.02)

                    tts_path = result.get("audio_path", "")
                    if tts_path and os.path.exists(tts_path):
                        with open(tts_path, "rb") as f:
                            audio_b64 = base64.b64encode(f.read()).decode()
                        await manager.send(cid, {
                            "type": "tts_audio",
                            "data": audio_b64,
                            "format": "wav",
                        })

                    try:
                        events = agent.calendar_service.list_events(max_results=20)
                        await manager.send(cid, {
                            "type": "calendar_update",
                            "events": events if isinstance(events, list) else [],
                        })
                    except Exception:
                        pass

                except Exception as e:
                    logger.error(f"Voice error: {e}")
                    await manager.send(cid, {"type": "error", "message": f"Voice error: {str(e)}"})
                finally:
                    audio_buffer = bytearray()

    except WebSocketDisconnect:
        manager.disconnect(cid)
    except Exception as e:
        logger.error(f"WS error for {cid}: {e}")
        manager.disconnect(cid)


# ─── Static Files & SPA ─────────────────────────────────────────

static_dir = PROJECT_ROOT / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/")
async def serve_spa():
    index = static_dir / "index.html"
    if index.exists():
        return HTMLResponse(index.read_text(encoding="utf-8"))
    return HTMLResponse(
        "<h1>Voice Scheduling Agent API</h1><p>Frontend not found. Visit <a href='/docs'>/docs</a> for API docs.</p>"
    )


# ─── Entry Point ─────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True, log_level="info")
