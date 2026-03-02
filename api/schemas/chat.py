"""Chat endpoint schemas."""
from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional


class ChatRequest(BaseModel):
    """Chat message request."""
    message: str = Field(..., min_length=1, max_length=4096, description="User message text")
    session_id: Optional[str] = Field(None, description="Optional session ID for conversation continuity")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Optional metadata")


class ReasoningStep(BaseModel):
    """A single step in the agent reasoning chain."""
    step: int
    state: str
    thought: str
    action: Optional[str] = None
    action_input: Optional[Dict[str, Any]] = None
    observation: Optional[str] = None
    timestamp: Optional[str] = None


class ChatResponse(BaseModel):
    """Chat response with reasoning chain."""
    response: str
    reasoning_chain: List[ReasoningStep] = []
    success: bool = True
    steps: int = 0
    execution_time_ms: float = 0.0
    session_id: Optional[str] = None
