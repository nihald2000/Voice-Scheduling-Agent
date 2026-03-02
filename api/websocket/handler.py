"""
WebSocket message handler.
Routes incoming WebSocket messages by type and orchestrates
the voice/text agent pipeline over the socket.
"""

import asyncio
import base64
import json
import logging
import os
import wave
from datetime import datetime
from typing import Any, Dict

from fastapi import WebSocket, WebSocketDisconnect

from api.websocket.manager import ConnectionManager

logger = logging.getLogger(__name__)


class WebSocketHandler:
    """
    Encapsulates all WS message routing logic.

    Keeps the WebSocket endpoint thin — all business logic lives here.
    This class is stateless per-request; connection state is held by the manager.
    """

    def __init__(self, manager: ConnectionManager, agent, settings):
        self.manager = manager
        self.agent = agent
        self.settings = settings

    async def handle_connection(self, websocket: WebSocket):
        """Main connection lifecycle: connect → loop → disconnect."""
        cid = await self.manager.connect(websocket)

        if not self.agent._initialized:
            await self.agent.initialize()

        # Send welcome payload
        await self.manager.send(cid, {
            "type": "connected",
            "id": cid,
            "tools": self.agent.registry.list_tools(),
            "model": self.agent.model,
        })

        audio_buffer = bytearray()
        audio_sample_rate = 16000

        try:
            while True:
                raw = await websocket.receive_text()
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    await self.manager.send(cid, {"type": "error", "message": "Invalid JSON"})
                    continue

                msg_type = msg.get("type", "")

                if msg_type == "ping":
                    await self.manager.send(cid, {"type": "pong"})

                elif msg_type == "text_message":
                    await self._handle_text(cid, msg)

                elif msg_type == "voice_start":
                    audio_buffer = bytearray()
                    audio_sample_rate = msg.get("sampleRate", 16000)
                    await self.manager.send(cid, {"type": "voice_ack", "status": "recording"})

                elif msg_type == "voice_chunk":
                    data = msg.get("data", "")
                    if data:
                        try:
                            audio_buffer.extend(base64.b64decode(data))
                        except Exception:
                            pass

                elif msg_type == "voice_end":
                    await self._handle_voice_end(cid, audio_buffer, audio_sample_rate)
                    audio_buffer = bytearray()

        except WebSocketDisconnect:
            self.manager.disconnect(cid)
        except Exception as e:
            logger.error(f"WS error for {cid}: {e}")
            self.manager.disconnect(cid)

    # ─── Private handlers ────────────────────────────────────────

    async def _handle_text(self, cid: str, msg: dict):
        """Handle a text_message from the client."""
        content = msg.get("content", "").strip()
        if not content:
            return

        await self.manager.send(cid, {
            "type": "agent_thinking",
            "step": "Processing your message...",
            "progress": 1,
            "total": 3,
        })

        try:
            result = await self.agent.process_text(content)
            response = result.get("response", "")
            reasoning = result.get("reasoning_chain", [])

            # Stream reasoning steps
            for i, step in enumerate(reasoning):
                await self.manager.send(cid, {
                    "type": "agent_thinking",
                    "step": step.get("thought", ""),
                    "state": step.get("state", ""),
                    "action": step.get("action"),
                    "progress": i + 1,
                    "total": len(reasoning),
                })

            # Stream response in chunks
            await self._stream_response(cid, response)

            # Push calendar update
            await self._push_calendar_update(cid)

        except Exception as e:
            logger.error(f"Agent error: {e}")
            await self.manager.send(cid, {"type": "error", "message": str(e)})

    async def _handle_voice_end(
        self, cid: str, audio_buffer: bytearray, sample_rate: int
    ):
        """Handle the voice_end message — transcribe, process, respond."""
        if not audio_buffer:
            await self.manager.send(cid, {"type": "error", "message": "No audio data received"})
            return

        await self.manager.send(cid, {
            "type": "agent_thinking",
            "step": "Transcribing audio...",
            "progress": 1,
            "total": 4,
        })

        output_dir = self.settings.output_dir
        os.makedirs(output_dir, exist_ok=True)
        audio_path = os.path.join(
            output_dir, f"ws_{cid}_{datetime.now().strftime('%H%M%S')}.wav"
        )

        try:
            # Write WAV
            with wave.open(audio_path, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sample_rate)
                wf.writeframes(bytes(audio_buffer))

            result = await self.agent.process_voice(audio_path)
            transcription = result.get("transcription", "")
            response = result.get("response", "")
            reasoning = result.get("reasoning_chain", [])

            await self.manager.send(cid, {"type": "transcript_final", "text": transcription})

            for i, step in enumerate(reasoning):
                await self.manager.send(cid, {
                    "type": "agent_thinking",
                    "step": step.get("thought", ""),
                    "state": step.get("state", ""),
                    "progress": i + 1,
                    "total": len(reasoning),
                })

            await self._stream_response(cid, response)

            # Send TTS audio
            tts_path = result.get("audio_path", "")
            if tts_path and os.path.exists(tts_path):
                with open(tts_path, "rb") as f:
                    audio_b64 = base64.b64encode(f.read()).decode()
                await self.manager.send(cid, {
                    "type": "tts_audio",
                    "data": audio_b64,
                    "format": "wav",
                })

            await self._push_calendar_update(cid)

        except Exception as e:
            logger.error(f"Voice error: {e}")
            await self.manager.send(cid, {"type": "error", "message": f"Voice error: {str(e)}"})

    async def _stream_response(self, cid: str, response: str, chunk_size: int = 60):
        """Stream a response string in small chunks for a typing effect."""
        for i in range(0, max(len(response), 1), chunk_size):
            chunk = response[i : i + chunk_size]
            done = (i + chunk_size) >= len(response)
            await self.manager.send(cid, {
                "type": "agent_response",
                "text": chunk,
                "done": done,
            })
            if not done:
                await asyncio.sleep(0.02)

    async def _push_calendar_update(self, cid: str):
        """Push the latest calendar events to the client."""
        try:
            events = self.agent.calendar_service.list_events(max_results=20)
            await self.manager.send(cid, {
                "type": "calendar_update",
                "events": events if isinstance(events, list) else [],
            })
        except Exception:
            pass
