"""
Calendar Router — CRUD endpoints for calendar events.
"""

import logging
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException

from api.schemas.calendar import (
    EventActionResponse,
    EventCreateRequest,
    EventListResponse,
)
from api.dependencies import get_agent, get_calendar_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["calendar"])


@router.get("/events", response_model=EventListResponse)
async def list_events(days: int = 7, calendar=Depends(get_calendar_service)):
    """List calendar events for the next N days."""
    try:
        now = datetime.now()
        end = now + timedelta(days=days)
        events = calendar.list_events(
            start_date=now.isoformat(),
            end_date=end.isoformat(),
            max_results=50,
        )
        event_list = events if isinstance(events, list) else []
        return EventListResponse(events=event_list, count=len(event_list))
    except Exception as e:
        logger.error(f"Failed to list events: {e}")
        return EventListResponse(events=[], count=0, error=str(e))


@router.post("/events", response_model=EventActionResponse)
async def create_event(
    payload: EventCreateRequest,
    calendar=Depends(get_calendar_service),
):
    """Create a new calendar event."""
    try:
        result = calendar.schedule_meeting(
            title=payload.title,
            start_datetime=payload.start,
            end_datetime=payload.end,
            description=payload.description or "",
            location=payload.location or "",
        )
        return EventActionResponse(success=True, event=result)
    except Exception as e:
        logger.error(f"Failed to create event: {e}")
        raise HTTPException(500, detail=str(e))


@router.delete("/events/{event_id}", response_model=EventActionResponse)
async def delete_event(event_id: str, calendar=Depends(get_calendar_service)):
    """Delete a calendar event by ID."""
    try:
        result = calendar.cancel_event(event_id=event_id)
        return EventActionResponse(success=True, result=result)
    except Exception as e:
        logger.error(f"Failed to delete event: {e}")
        raise HTTPException(500, detail=str(e))
