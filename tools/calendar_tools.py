"""
Calendar Tools - Agentic wrappers around the CalendarService.
Each tool is a self-contained, discoverable unit.
"""

import logging
import json
from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta

from tools.base_tool import BaseTool, ToolResult

logger = logging.getLogger(__name__)


class ScheduleMeetingTool(BaseTool):
    """Tool to schedule a meeting on Google Calendar."""

    def __init__(self, calendar_service):
        self._calendar = calendar_service

    @property
    def name(self) -> str:
        return "schedule_meeting"

    @property
    def description(self) -> str:
        return (
            "Schedule a meeting or event in the user's Google Calendar. "
            "Use this when the user wants to create a new meeting, appointment, or event."
        )

    @property
    def parameters_schema(self) -> Dict:
        return {
            "type": "object",
            "properties": {
                "title": {
                    "type": "string",
                    "description": "Title or summary of the meeting",
                },
                "start_datetime": {
                    "type": "string",
                    "description": "Start date and time in ISO format (YYYY-MM-DDTHH:MM:SS)",
                },
                "end_datetime": {
                    "type": "string",
                    "description": "End date and time in ISO format (YYYY-MM-DDTHH:MM:SS)",
                },
                "description": {
                    "type": "string",
                    "description": "Optional detailed description of the meeting",
                },
                "attendees": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional list of attendee email addresses",
                },
                "location": {
                    "type": "string",
                    "description": "Optional meeting location or video conference link",
                },
            },
            "required": ["title", "start_datetime", "end_datetime"],
        }

    async def execute(self, **kwargs) -> ToolResult:
        try:
            result = self._calendar.schedule_meeting(
                title=kwargs["title"],
                start_datetime=kwargs["start_datetime"],
                end_datetime=kwargs["end_datetime"],
                description=kwargs.get("description"),
                attendees=kwargs.get("attendees"),
                location=kwargs.get("location"),
            )
            return ToolResult(
                success=True,
                data=result,
                message=f"Meeting '{kwargs['title']}' scheduled successfully.",
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e), message=f"Failed to schedule meeting: {e}")


class SetReminderTool(BaseTool):
    """Tool to set a reminder."""

    def __init__(self, calendar_service):
        self._calendar = calendar_service

    @property
    def name(self) -> str:
        return "set_reminder"

    @property
    def description(self) -> str:
        return "Set a reminder for a specific date and time. Creates a short calendar event as a reminder."

    @property
    def parameters_schema(self) -> Dict:
        return {
            "type": "object",
            "properties": {
                "title": {
                    "type": "string",
                    "description": "What to be reminded about",
                },
                "reminder_datetime": {
                    "type": "string",
                    "description": "When to send the reminder in ISO format (YYYY-MM-DDTHH:MM:SS)",
                },
                "description": {
                    "type": "string",
                    "description": "Optional additional details about the reminder",
                },
            },
            "required": ["title", "reminder_datetime"],
        }

    async def execute(self, **kwargs) -> ToolResult:
        try:
            result = self._calendar.set_reminder(
                title=kwargs["title"],
                reminder_datetime=kwargs["reminder_datetime"],
                description=kwargs.get("description"),
            )
            return ToolResult(
                success=True,
                data=result,
                message=f"Reminder '{kwargs['title']}' set successfully.",
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e), message=f"Failed to set reminder: {e}")


class ListEventsTool(BaseTool):
    """Tool to list upcoming calendar events."""

    def __init__(self, calendar_service):
        self._calendar = calendar_service

    @property
    def name(self) -> str:
        return "list_events"

    @property
    def description(self) -> str:
        return (
            "List upcoming events from the user's calendar. "
            "Use this when the user asks about their schedule, meetings, or availability."
        )

    @property
    def parameters_schema(self) -> Dict:
        return {
            "type": "object",
            "properties": {
                "start_date": {
                    "type": "string",
                    "description": "Start date (YYYY-MM-DD). Defaults to today.",
                },
                "end_date": {
                    "type": "string",
                    "description": "End date (YYYY-MM-DD). Defaults to 7 days from start.",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Maximum number of events to return. Defaults to 10.",
                },
            },
        }

    async def execute(self, **kwargs) -> ToolResult:
        try:
            events = self._calendar.list_events(
                start_date=kwargs.get("start_date"),
                end_date=kwargs.get("end_date"),
                max_results=kwargs.get("max_results", 10),
            )
            return ToolResult(
                success=True,
                data={"events": events, "count": len(events)},
                message=f"Found {len(events)} upcoming events.",
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e), message=f"Failed to list events: {e}")


class CancelEventTool(BaseTool):
    """Tool to cancel/delete a calendar event."""

    def __init__(self, calendar_service):
        self._calendar = calendar_service

    @property
    def name(self) -> str:
        return "cancel_event"

    @property
    def description(self) -> str:
        return "Cancel or delete an event from the calendar by its ID or title."

    @property
    def parameters_schema(self) -> Dict:
        return {
            "type": "object",
            "properties": {
                "event_id": {
                    "type": "string",
                    "description": "The ID of the event to cancel",
                },
                "event_title": {
                    "type": "string",
                    "description": "The title of the event to help identify it",
                },
            },
        }

    async def execute(self, **kwargs) -> ToolResult:
        try:
            result = self._calendar.cancel_event(
                event_id=kwargs.get("event_id"),
                event_title=kwargs.get("event_title"),
            )
            if result.get("status") == "success":
                return ToolResult(success=True, data=result, message="Event cancelled successfully.")
            else:
                return ToolResult(success=False, data=result, message=result.get("message", "Failed to cancel event"))
        except Exception as e:
            return ToolResult(success=False, error=str(e), message=f"Failed to cancel event: {e}")


def register_calendar_tools(registry, calendar_service):
    """Register all calendar tools in the given registry."""
    registry.register(ScheduleMeetingTool(calendar_service))
    registry.register(SetReminderTool(calendar_service))
    registry.register(ListEventsTool(calendar_service))
    registry.register(CancelEventTool(calendar_service))
    logger.info("Calendar tools registered")
