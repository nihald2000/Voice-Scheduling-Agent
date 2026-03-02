"""
Error handling middleware.
Catches unhandled exceptions and returns structured JSON error responses.
"""

import logging
import traceback
from datetime import datetime

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    """
    Global error handler that ensures every response is valid JSON.
    Logs the full traceback server-side while returning a clean error to clients.
    """

    async def dispatch(self, request: Request, call_next):
        try:
            return await call_next(request)
        except Exception as exc:
            logger.error(
                f"Unhandled exception on {request.method} {request.url.path}: {exc}",
                exc_info=True,
            )
            return JSONResponse(
                status_code=500,
                content={
                    "error": "Internal Server Error",
                    "detail": str(exc),
                    "path": str(request.url.path),
                    "timestamp": datetime.now().isoformat(),
                },
            )
