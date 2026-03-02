"""
Voice Router — Handles voice upload, transcription, and TTS response.
"""

import logging
import os
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from api.schemas.voice import VoiceResponse
from api.dependencies import get_agent, get_app_settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["voice"])


@router.post("/voice", response_model=VoiceResponse)
async def voice_upload(
    audio: UploadFile = File(...),
    agent=Depends(get_agent),
    settings=Depends(get_app_settings),
):
    """
    Upload a WAV audio file for voice processing.

    Pipeline: Audio → STT → Agent ReAct → TTS → Response
    """
    output_dir = settings.output_dir
    os.makedirs(output_dir, exist_ok=True)
    audio_path = os.path.join(
        output_dir, f"upload_{datetime.now().strftime('%Y%m%d_%H%M%S')}.wav"
    )

    content = await audio.read()
    with open(audio_path, "wb") as f:
        f.write(content)

    try:
        result = await agent.process_voice(audio_path)
        audio_file = result.get("audio_path", "")
        return VoiceResponse(
            transcription=result.get("transcription", ""),
            response=result.get("response", ""),
            reasoning_chain=result.get("reasoning_chain", []),
            audio_url=(
                f"/api/audio/{Path(audio_file).name}" if audio_file else None
            ),
        )
    except Exception as e:
        logger.error(f"Voice processing error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Voice processing error: {str(e)}")


@router.get("/audio/{filename}")
async def serve_audio(filename: str, settings=Depends(get_app_settings)):
    """Serve a generated TTS audio file."""
    path = Path(settings.output_dir) / filename
    if path.exists() and path.suffix in (".wav", ".mp3", ".ogg"):
        return FileResponse(str(path), media_type="audio/wav")
    raise HTTPException(404, "Audio file not found")
