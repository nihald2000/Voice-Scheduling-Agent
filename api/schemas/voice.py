"""Voice endpoint schemas."""
from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional


class VoiceResponse(BaseModel):
    """Voice processing response."""
    transcription: str = ""
    response: str = ""
    reasoning_chain: List[Dict[str, Any]] = []
    audio_url: Optional[str] = None
    success: bool = True
    execution_time_ms: float = 0.0
