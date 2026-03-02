"""
Intent Detection Metric.
Evaluates whether the agent correctly identifies user intent
(schedule, cancel, list, remind, check conflicts, etc.)
"""

from typing import Any, Dict, List

# Canonical intent labels used in the scheduling agent
VALID_INTENTS = [
    "schedule_meeting",
    "set_reminder",
    "list_events",
    "cancel_event",
    "check_conflicts",
    "find_available_slots",
    "smart_schedule",
    "get_current_time",
    "general_conversation",
    "unclear",
]


def intent_accuracy(
    expected_intent: str,
    actual_intent: str,
) -> Dict[str, Any]:
    """
    Exact-match intent classification accuracy.

    Args:
        expected_intent: The ground-truth intent label.
        actual_intent: The intent the agent detected (inferred from tool call or classification).

    Returns:
        Dict with match, expected, actual.
    """
    match = expected_intent.lower().strip() == actual_intent.lower().strip()
    return {
        "match": match,
        "score": 1.0 if match else 0.0,
        "expected": expected_intent,
        "actual": actual_intent,
    }


def intent_from_tool_calls(tool_calls: List[str]) -> str:
    """
    Infer the user's intent from the tool(s) the agent called.
    This maps tool names back to canonical intents.
    """
    tool_to_intent = {
        "schedule_meeting": "schedule_meeting",
        "set_reminder": "set_reminder",
        "list_events": "list_events",
        "cancel_event": "cancel_event",
        "check_conflicts": "check_conflicts",
        "find_available_slots": "find_available_slots",
        "smart_schedule_suggestion": "smart_schedule",
        "get_current_time": "get_current_time",
    }
    for tool in tool_calls:
        if tool in tool_to_intent:
            return tool_to_intent[tool]
    return "general_conversation" if not tool_calls else "unclear"
