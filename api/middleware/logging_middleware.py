"""
Request logging middleware.
Logs method, path, status code, and response time for every request.
"""

import logging
import time

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("api.access")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Logs every HTTP request with timing information."""

    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000

        # Skip static file noise
        path = request.url.path
        if not path.startswith("/static"):
            logger.info(
                "%s %s → %d (%.1f ms)",
                request.method,
                path,
                response.status_code,
                elapsed_ms,
            )

        response.headers["X-Response-Time-Ms"] = f"{elapsed_ms:.1f}"
        return response
