"""
Scheduling Intelligence Tools.
Smart tools for conflict detection, availability finding, and scheduling suggestions.
"""

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from tools.base_tool import BaseTool, ToolResult

logger = logging.getLogger(__name__)


class CheckConflictsTool(BaseTool):
    """Check for scheduling conflicts before creating an event."""

    def __init__(self, calendar_service):
        self._calendar = calendar_service

    @property
    def name(self) -> str:
        return "check_conflicts"

    @property
    def description(self) -> str:
        return (
            "Check if a proposed meeting time conflicts with existing calendar events. "
            "Use this BEFORE scheduling a meeting to avoid double-booking."
        )

    @property
    def parameters_schema(self) -> Dict:
        return {
            "type": "object",
            "properties": {
                "start_datetime": {
                    "type": "string",
                    "description": "Proposed start time in ISO format (YYYY-MM-DDTHH:MM:SS)",
                },
                "end_datetime": {
                    "type": "string",
                    "description": "Proposed end time in ISO format (YYYY-MM-DDTHH:MM:SS)",
                },
            },
            "required": ["start_datetime", "end_datetime"],
        }

    async def execute(self, **kwargs) -> ToolResult:
        try:
            start_str = kwargs["start_datetime"]
            end_str = kwargs["end_datetime"]

            # Parse proposed times
            proposed_start = datetime.fromisoformat(start_str.replace("Z", "+00:00"))
            proposed_end = datetime.fromisoformat(end_str.replace("Z", "+00:00"))

            # Get events around that time
            check_start = (proposed_start - timedelta(hours=2)).strftime("%Y-%m-%d")
            check_end = (proposed_end + timedelta(hours=2)).strftime("%Y-%m-%d")

            events = self._calendar.list_events(
                start_date=check_start,
                end_date=check_end,
                max_results=20,
            )

            conflicts = []
            for event in events:
                event_start_str = event.get("start", "")
                event_end_str = event.get("end", "")
                if not event_start_str or not event_end_str:
                    continue

                try:
                    event_start = datetime.fromisoformat(event_start_str.replace("Z", "+00:00"))
                    event_end = datetime.fromisoformat(event_end_str.replace("Z", "+00:00"))
                except (ValueError, TypeError):
                    continue

                # Check overlap
                if proposed_start < event_end and proposed_end > event_start:
                    conflicts.append({
                        "title": event.get("title", "Unknown"),
                        "start": event_start_str,
                        "end": event_end_str,
                        "id": event.get("id"),
                    })

            if conflicts:
                return ToolResult(
                    success=True,
                    data={"has_conflicts": True, "conflicts": conflicts},
                    message=f"Found {len(conflicts)} conflicting event(s): {', '.join(c['title'] for c in conflicts)}",
                )
            else:
                return ToolResult(
                    success=True,
                    data={"has_conflicts": False, "conflicts": []},
                    message="No conflicts found. The time slot is available.",
                )

        except Exception as e:
            return ToolResult(success=False, error=str(e), message=f"Failed to check conflicts: {e}")


class FindAvailableSlotsTool(BaseTool):
    """Find available time slots in the user's calendar."""

    def __init__(self, calendar_service):
        self._calendar = calendar_service

    @property
    def name(self) -> str:
        return "find_available_slots"

    @property
    def description(self) -> str:
        return (
            "Find available time slots in the user's calendar for scheduling. "
            "Use when the user asks 'when am I free?' or needs to find open times."
        )

    @property
    def parameters_schema(self) -> Dict:
        return {
            "type": "object",
            "properties": {
                "date": {
                    "type": "string",
                    "description": "Date to check availability (YYYY-MM-DD). Defaults to today.",
                },
                "duration_minutes": {
                    "type": "integer",
                    "description": "Required duration in minutes. Defaults to 60.",
                },
                "working_hours_start": {
                    "type": "string",
                    "description": "Start of working hours (HH:MM). Defaults to 09:00.",
                },
                "working_hours_end": {
                    "type": "string",
                    "description": "End of working hours (HH:MM). Defaults to 17:00.",
                },
            },
        }

    async def execute(self, **kwargs) -> ToolResult:
        try:
            date_str = kwargs.get("date", datetime.now().strftime("%Y-%m-%d"))
            duration = kwargs.get("duration_minutes", 60)
            wh_start = kwargs.get("working_hours_start", "09:00")
            wh_end = kwargs.get("working_hours_end", "17:00")

            # Parse working hours
            day = datetime.strptime(date_str, "%Y-%m-%d")
            start_h, start_m = map(int, wh_start.split(":"))
            end_h, end_m = map(int, wh_end.split(":"))
            day_start = day.replace(hour=start_h, minute=start_m, second=0)
            day_end = day.replace(hour=end_h, minute=end_m, second=0)

            # Get events for the day
            events = self._calendar.list_events(
                start_date=date_str,
                end_date=(day + timedelta(days=1)).strftime("%Y-%m-%d"),
                max_results=50,
            )

            # Parse event times into busy blocks
            busy_blocks = []
            for event in events:
                try:
                    es = datetime.fromisoformat(event["start"].replace("Z", "+00:00")).replace(tzinfo=None)
                    ee = datetime.fromisoformat(event["end"].replace("Z", "+00:00")).replace(tzinfo=None)
                    busy_blocks.append((es, ee))
                except (ValueError, TypeError, KeyError):
                    continue

            busy_blocks.sort(key=lambda x: x[0])

            # Find free slots
            free_slots = []
            current = day_start
            for bs, be in busy_blocks:
                if current + timedelta(minutes=duration) <= bs:
                    free_slots.append({
                        "start": current.isoformat(),
                        "end": bs.isoformat(),
                        "duration_minutes": int((bs - current).total_seconds() / 60),
                    })
                current = max(current, be)

            # Check remaining time after last event
            if current + timedelta(minutes=duration) <= day_end:
                free_slots.append({
                    "start": current.isoformat(),
                    "end": day_end.isoformat(),
                    "duration_minutes": int((day_end - current).total_seconds() / 60),
                })

            return ToolResult(
                success=True,
                data={"date": date_str, "available_slots": free_slots, "slot_count": len(free_slots)},
                message=f"Found {len(free_slots)} available time slot(s) on {date_str}.",
            )

        except Exception as e:
            return ToolResult(success=False, error=str(e), message=f"Failed to find available slots: {e}")


class SmartScheduleSuggestionTool(BaseTool):
    """Suggest optimal meeting times based on preferences and availability."""

    def __init__(self, calendar_service, memory=None):
        self._calendar = calendar_service
        self._memory = memory

    @property
    def name(self) -> str:
        return "suggest_meeting_time"

    @property
    def description(self) -> str:
        return (
            "Suggest optimal meeting times based on calendar availability and user preferences. "
            "Use this when the user asks for scheduling suggestions or says 'find a good time'."
        )

    @property
    def parameters_schema(self) -> Dict:
        return {
            "type": "object",
            "properties": {
                "duration_minutes": {
                    "type": "integer",
                    "description": "Meeting duration in minutes. Defaults to 60.",
                },
                "preferred_time_of_day": {
                    "type": "string",
                    "enum": ["morning", "afternoon", "any"],
                    "description": "Preferred time of day. Defaults to 'any'.",
                },
                "days_to_check": {
                    "type": "integer",
                    "description": "Number of days ahead to check. Defaults to 5.",
                },
            },
        }

    async def execute(self, **kwargs) -> ToolResult:
        try:
            duration = kwargs.get("duration_minutes", 60)
            preferred_time = kwargs.get("preferred_time_of_day", "any")
            days_to_check = kwargs.get("days_to_check", 5)

            suggestions = []
            today = datetime.now()

            for day_offset in range(1, days_to_check + 1):
                check_date = today + timedelta(days=day_offset)
                if check_date.weekday() >= 5:  # Skip weekends
                    continue

                date_str = check_date.strftime("%Y-%m-%d")

                # Determine working hours based on preference
                if preferred_time == "morning":
                    wh_start, wh_end = "09:00", "12:00"
                elif preferred_time == "afternoon":
                    wh_start, wh_end = "13:00", "17:00"
                else:
                    wh_start, wh_end = "09:00", "17:00"

                # Find slots using the availability finder logic
                slot_tool = FindAvailableSlotsTool(self._calendar)
                result = await slot_tool.execute(
                    date=date_str,
                    duration_minutes=duration,
                    working_hours_start=wh_start,
                    working_hours_end=wh_end,
                )

                if result.success and result.data:
                    for slot in result.data.get("available_slots", []):
                        if slot["duration_minutes"] >= duration:
                            suggestions.append({
                                "date": date_str,
                                "day_of_week": check_date.strftime("%A"),
                                "start": slot["start"],
                                "available_minutes": slot["duration_minutes"],
                            })

                if len(suggestions) >= 5:
                    break

            return ToolResult(
                success=True,
                data={"suggestions": suggestions[:5]},
                message=f"Found {min(len(suggestions), 5)} scheduling suggestion(s).",
            )

        except Exception as e:
            return ToolResult(success=False, error=str(e), message=f"Failed to generate suggestions: {e}")


class GetCurrentTimeTool(BaseTool):
    """Get the current date and time."""

    @property
    def name(self) -> str:
        return "get_current_time"

    @property
    def description(self) -> str:
        return "Get the current date, time, and day of the week. Use this when you need to know what day/time it is."

    @property
    def parameters_schema(self) -> Dict:
        return {"type": "object", "properties": {}}

    async def execute(self, **kwargs) -> ToolResult:
        now = datetime.now()
        return ToolResult(
            success=True,
            data={
                "datetime": now.isoformat(),
                "date": now.strftime("%Y-%m-%d"),
                "time": now.strftime("%H:%M:%S"),
                "day_of_week": now.strftime("%A"),
                "readable": now.strftime("%A, %B %d, %Y at %I:%M %p"),
            },
            message=f"Current time: {now.strftime('%A, %B %d, %Y at %I:%M %p')}",
        )


def register_scheduling_tools(registry, calendar_service, memory=None):
    """Register all scheduling intelligence tools."""
    registry.register(CheckConflictsTool(calendar_service))
    registry.register(FindAvailableSlotsTool(calendar_service))
    registry.register(SmartScheduleSuggestionTool(calendar_service, memory))
    registry.register(GetCurrentTimeTool())
    logger.info("Scheduling intelligence tools registered")
