"""Agent status and memory schemas."""
from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional


class ToolInfo(BaseModel):
    """Tool description."""
    name: str
    description: str


class MemoryInfo(BaseModel):
    """Agent memory statistics."""
    conversation_count: int = 0
    long_term_count: int = 0
    preferences: Dict[str, Any] = {}


class AgentStatusResponse(BaseModel):
    """Agent status information."""
    initialized: bool
    state: Optional[str] = None
    tools: List[Dict[str, Any]] = []
    memory: Optional[MemoryInfo] = None
    model: Optional[str] = None


class AgentMemoryResponse(BaseModel):
    """Agent memory details."""
    short_term: List[Dict[str, Any]] = []
    long_term_count: int = 0
    preferences: Dict[str, Any] = {}
    working: Dict[str, Any] = {}
    error: Optional[str] = None


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = "healthy"
    initialized: bool = False
    tools: List[str] = []
    timestamp: str = ""
    version: str = "2.0.0"
