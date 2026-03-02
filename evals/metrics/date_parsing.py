"""
Date Parsing Accuracy Metric.
Evaluates how well the agent (and the date_parser utility) converts
natural language date/time expressions to correct ISO-8601 timestamps.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, Optional


def date_parsing_accuracy(
    expected_iso: str,
    actual_iso: str,
    tolerance_minutes: int = 30,
) -> Dict[str, Any]:
    """
    Compare expected vs actual ISO datetime strings.

    Args:
        expected_iso: Ground-truth ISO datetime (e.g. "2025-01-15T14:00:00").
        actual_iso: Agent-produced ISO datetime.
        tolerance_minutes: How much deviation is acceptable.

    Returns:
        Dict with exact_match, within_tolerance, deviation_minutes.
    """
    try:
        exp_dt = _parse_iso(expected_iso)
        act_dt = _parse_iso(actual_iso)
    except ValueError as e:
        return {
            "exact_match": False,
            "within_tolerance": False,
            "deviation_minutes": None,
            "error": str(e),
        }

    deviation = abs((act_dt - exp_dt).total_seconds()) / 60
    date_match = exp_dt.date() == act_dt.date()

    return {
        "exact_match": expected_iso.split("T")[0] == actual_iso.split("T")[0]
                       and deviation < 1,
        "date_match": date_match,
        "within_tolerance": deviation <= tolerance_minutes,
        "deviation_minutes": round(deviation, 1),
        "expected": expected_iso,
        "actual": actual_iso,
    }


def _parse_iso(iso_str: str) -> datetime:
    """Parse ISO string, stripping timezone suffix if present."""
    clean = iso_str.replace("Z", "+00:00")
    # Try common formats
    for fmt in (
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d",
        "%Y-%m-%dT%H:%M:%S%z",
    ):
        try:
            return datetime.strptime(clean[:len(datetime.now().strftime(fmt))], fmt)
        except (ValueError, IndexError):
            continue
    # Last resort
    return datetime.fromisoformat(clean)
