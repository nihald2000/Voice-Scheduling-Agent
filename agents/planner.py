"""
Task Planner for multi-step agentic reasoning.
Decomposes complex user requests into executable sub-tasks.
"""

import logging
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from enum import Enum
from datetime import datetime

logger = logging.getLogger(__name__)


class TaskStatus(Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class SubTask:
    """A single sub-task in a plan."""
    id: int
    description: str
    tool_name: Optional[str] = None
    tool_args: Optional[Dict] = None
    status: TaskStatus = TaskStatus.PENDING
    result: Optional[Any] = None
    error: Optional[str] = None
    depends_on: List[int] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "description": self.description,
            "tool_name": self.tool_name,
            "tool_args": self.tool_args,
            "status": self.status.value,
            "result": str(self.result)[:200] if self.result else None,
            "error": self.error,
            "depends_on": self.depends_on,
        }


@dataclass
class TaskPlan:
    """A plan consisting of ordered sub-tasks."""
    goal: str
    sub_tasks: List[SubTask] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    status: TaskStatus = TaskStatus.PENDING

    @property
    def progress(self) -> float:
        if not self.sub_tasks:
            return 1.0
        done = sum(1 for t in self.sub_tasks if t.status in (TaskStatus.COMPLETED, TaskStatus.SKIPPED))
        return done / len(self.sub_tasks)

    @property
    def next_task(self) -> Optional[SubTask]:
        """Get the next executable task (dependencies resolved)."""
        completed_ids = {
            t.id for t in self.sub_tasks
            if t.status in (TaskStatus.COMPLETED, TaskStatus.SKIPPED)
        }
        for task in self.sub_tasks:
            if task.status == TaskStatus.PENDING:
                if all(dep in completed_ids for dep in task.depends_on):
                    return task
        return None

    @property
    def is_complete(self) -> bool:
        return all(
            t.status in (TaskStatus.COMPLETED, TaskStatus.SKIPPED, TaskStatus.FAILED)
            for t in self.sub_tasks
        )

    def to_dict(self) -> Dict:
        return {
            "goal": self.goal,
            "status": self.status.value,
            "progress": f"{self.progress:.0%}",
            "sub_tasks": [t.to_dict() for t in self.sub_tasks],
        }


class TaskPlanner:
    """
    Decomposes user intents into executable plans.

    Works with the LLM to:
    1. Analyze user request complexity
    2. Break into ordered sub-tasks
    3. Identify tool calls needed
    4. Track execution progress
    """

    # Intent patterns that map to common plans
    INTENT_PATTERNS = {
        "schedule_meeting": {
            "keywords": ["schedule", "book", "create meeting", "set up meeting", "arrange"],
            "default_plan": [
                {"description": "Check for scheduling conflicts", "tool": "check_conflicts"},
                {"description": "Schedule the meeting", "tool": "schedule_meeting"},
                {"description": "Confirm meeting created", "tool": None},
            ],
        },
        "reschedule": {
            "keywords": ["reschedule", "move meeting", "change time", "postpone"],
            "default_plan": [
                {"description": "Find the existing event", "tool": "list_events"},
                {"description": "Check new time availability", "tool": "check_conflicts"},
                {"description": "Cancel old event", "tool": "cancel_event"},
                {"description": "Create event at new time", "tool": "schedule_meeting"},
            ],
        },
        "list_schedule": {
            "keywords": ["what's on", "show schedule", "my events", "what meetings", "free time", "calendar"],
            "default_plan": [
                {"description": "Retrieve upcoming events", "tool": "list_events"},
                {"description": "Summarize schedule", "tool": None},
            ],
        },
        "cancel_event": {
            "keywords": ["cancel", "delete", "remove event", "remove meeting"],
            "default_plan": [
                {"description": "Find the event to cancel", "tool": "list_events"},
                {"description": "Cancel the event", "tool": "cancel_event"},
                {"description": "Confirm cancellation", "tool": None},
            ],
        },
        "set_reminder": {
            "keywords": ["remind", "reminder", "don't forget", "alert me"],
            "default_plan": [
                {"description": "Set the reminder", "tool": "set_reminder"},
                {"description": "Confirm reminder set", "tool": None},
            ],
        },
        "find_free_time": {
            "keywords": ["free time", "available", "when can I", "open slot", "availability"],
            "default_plan": [
                {"description": "List events for the period", "tool": "list_events"},
                {"description": "Find available time slots", "tool": "find_available_slots"},
                {"description": "Suggest best times", "tool": None},
            ],
        },
    }

    def detect_intent(self, user_input: str) -> Optional[str]:
        """Detect the user's intent from their message."""
        input_lower = user_input.lower()
        best_match = None
        best_score = 0

        for intent, config in self.INTENT_PATTERNS.items():
            score = sum(1 for kw in config["keywords"] if kw in input_lower)
            if score > best_score:
                best_score = score
                best_match = intent

        if best_match:
            logger.info(f"Detected intent: {best_match} (score: {best_score})")
        return best_match

    def create_plan(self, goal: str, intent: Optional[str] = None) -> TaskPlan:
        """
        Create an execution plan for a user goal.

        Args:
            goal: The user's stated goal
            intent: Detected intent (or None for LLM-driven planning)

        Returns:
            TaskPlan with ordered sub-tasks
        """
        plan = TaskPlan(goal=goal)

        if intent and intent in self.INTENT_PATTERNS:
            pattern = self.INTENT_PATTERNS[intent]
            for i, step in enumerate(pattern["default_plan"]):
                task = SubTask(
                    id=i + 1,
                    description=step["description"],
                    tool_name=step.get("tool"),
                    depends_on=[i] if i > 0 else [],
                )
                plan.sub_tasks.append(task)
        else:
            # Generic single-step plan (LLM will figure it out)
            plan.sub_tasks.append(
                SubTask(
                    id=1,
                    description="Process user request with LLM reasoning",
                    tool_name=None,
                )
            )

        logger.info(f"Created plan with {len(plan.sub_tasks)} steps for: {goal[:80]}")
        return plan

    def update_task_status(
        self,
        plan: TaskPlan,
        task_id: int,
        status: TaskStatus,
        result: Optional[Any] = None,
        error: Optional[str] = None,
    ):
        """Update the status of a sub-task."""
        for task in plan.sub_tasks:
            if task.id == task_id:
                task.status = status
                task.result = result
                task.error = error
                break

        # Update plan status
        if plan.is_complete:
            has_failures = any(t.status == TaskStatus.FAILED for t in plan.sub_tasks)
            plan.status = TaskStatus.FAILED if has_failures else TaskStatus.COMPLETED
        else:
            plan.status = TaskStatus.IN_PROGRESS
