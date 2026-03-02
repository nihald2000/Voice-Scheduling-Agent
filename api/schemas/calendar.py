"""Calendar endpoint schemas."""
from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional


class CalendarEvent(BaseModel):
    """Calendar event schema."""
    id: Optional[str] = None
    title: str
    start: str
    end: str
    description: Optional[str] = ""
    location: Optional[str] = ""
    attendees: Optional[List[str]] = []
    link: Optional[str] = None


class EventCreateRequest(BaseModel):
    """Request to create a calendar event."""
    title: str = Field(..., min_length=1, max_length=500)
    start: str = Field(..., description="ISO 8601 datetime string")
    end: str = Field(..., description="ISO 8601 datetime string")
    description: Optional[str] = ""
    location: Optional[str] = ""
    attendees: Optional[List[str]] = []


class EventListResponse(BaseModel):
    """List of calendar events."""
    events: List[Dict[str, Any]] = []
    count: int = 0
    error: Optional[str] = None


class EventActionResponse(BaseModel):
    """Response for event create/delete actions."""
    success: bool
    event: Optional[Dict[str, Any]] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
