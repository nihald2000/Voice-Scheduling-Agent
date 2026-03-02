"""
Rate limiter middleware.
Simple in-memory token-bucket rate limiter per IP.
For production at scale, replace with Redis-based rate limiting.
"""

import logging
import time
from collections import defaultdict
from typing import Dict, Tuple

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


class RateLimiterMiddleware(BaseHTTPMiddleware):
    """
    Token-bucket rate limiter per client IP.

    Parameters:
        requests_per_minute: Max requests allowed per minute per IP.
        burst: Maximum burst size (bucket capacity).

    For horizontal scaling, swap the in-memory store for Redis.
    """

    def __init__(self, app, requests_per_minute: int = 60, burst: int = 10):
        super().__init__(app)
        self.rate = requests_per_minute / 60.0  # tokens per second
        self.burst = burst
        self._buckets: Dict[str, Tuple[float, float]] = defaultdict(
            lambda: (burst, time.monotonic())
        )

    async def dispatch(self, request: Request, call_next):
        # Don't rate-limit static assets or health checks
        path = request.url.path
        if path.startswith("/static") or path == "/api/health":
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        tokens, last_time = self._buckets[client_ip]

        now = time.monotonic()
        elapsed = now - last_time
        tokens = min(self.burst, tokens + elapsed * self.rate)

        if tokens < 1:
            logger.warning(f"Rate limit exceeded for {client_ip}")
            return JSONResponse(
                status_code=429,
                content={
                    "error": "Too Many Requests",
                    "detail": "Rate limit exceeded. Please slow down.",
                    "retry_after_seconds": int((1 - tokens) / self.rate) + 1,
                },
            )

        tokens -= 1
        self._buckets[client_ip] = (tokens, now)
        return await call_next(request)
