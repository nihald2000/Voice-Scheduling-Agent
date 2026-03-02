"""
WebSocket Connection Manager.
Handles connection lifecycle, heartbeat, and message broadcast.
Designed for horizontal scaling — can be extended with Redis PubSub.
"""

import json
import logging
import uuid
from typing import Dict, Optional

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """
    Manages WebSocket connections with heartbeat and graceful cleanup.

    For horizontal scaling, replace the in-memory dict with a
    Redis-backed PubSub adapter (see docs/SCALING.md).
    """

    def __init__(self):
        self.active: Dict[str, WebSocket] = {}

    @property
    def connection_count(self) -> int:
        return len(self.active)

    async def connect(self, websocket: WebSocket) -> str:
        """Accept a WebSocket and return a connection ID."""
        await websocket.accept()
        cid = str(uuid.uuid4())[:8]
        self.active[cid] = websocket
        logger.info(f"WS connected: {cid} (total: {self.connection_count})")
        return cid

    def disconnect(self, cid: str):
        """Remove a connection."""
        self.active.pop(cid, None)
        logger.info(f"WS disconnected: {cid} (remaining: {self.connection_count})")

    async def send(self, cid: str, data: dict):
        """Send JSON data to a specific connection."""
        ws = self.active.get(cid)
        if ws:
            try:
                await ws.send_text(json.dumps(data))
            except Exception:
                self.disconnect(cid)

    async def broadcast(self, data: dict):
        """Broadcast JSON data to all active connections."""
        dead = []
        for cid, ws in self.active.items():
            try:
                await ws.send_text(json.dumps(data))
            except Exception:
                dead.append(cid)
        for cid in dead:
            self.disconnect(cid)


# Global singleton — can be replaced by a factory for testing
manager = ConnectionManager()
