"""
Tool Call Accuracy Metric.
Measures whether the agent selects the correct tool(s) for a given input.
"""

from typing import Any, Dict, List, Optional


def tool_call_accuracy(
    expected_tools: List[str],
    actual_tools: List[str],
) -> Dict[str, Any]:
    """
    Compute precision, recall, and F1 for tool selection.

    Args:
        expected_tools: List of tool names that should have been called.
        actual_tools: List of tool names that were actually called.

    Returns:
        Dict with precision, recall, f1, exact_match, and details.
    """
    expected_set = set(expected_tools)
    actual_set = set(actual_tools)

    if not expected_set and not actual_set:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0, "exact_match": True}

    true_positives = expected_set & actual_set
    precision = len(true_positives) / len(actual_set) if actual_set else 0.0
    recall = len(true_positives) / len(expected_set) if expected_set else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "exact_match": expected_set == actual_set,
        "missing_tools": sorted(expected_set - actual_set),
        "extra_tools": sorted(actual_set - expected_set),
    }


def tool_argument_accuracy(
    expected_args: Dict[str, Any],
    actual_args: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Compare expected vs actual tool arguments.

    Performs deep comparison with tolerance for datetime strings
    (matches if the date portion is correct even if time differs slightly).
    """
    if not expected_args and not actual_args:
        return {"accuracy": 1.0, "matching_keys": [], "mismatched_keys": []}

    all_keys = set(expected_args.keys()) | set(actual_args.keys())
    matching = []
    mismatched = []

    for key in all_keys:
        exp_val = expected_args.get(key)
        act_val = actual_args.get(key)

        if exp_val == act_val:
            matching.append(key)
        elif isinstance(exp_val, str) and isinstance(act_val, str):
            # Fuzzy datetime matching — compare date portion
            if "T" in exp_val and "T" in act_val:
                if exp_val.split("T")[0] == act_val.split("T")[0]:
                    matching.append(key)
                    continue
            mismatched.append({"key": key, "expected": exp_val, "actual": act_val})
        else:
            mismatched.append({"key": key, "expected": exp_val, "actual": act_val})

    accuracy = len(matching) / len(all_keys) if all_keys else 1.0

    return {
        "accuracy": round(accuracy, 4),
        "matching_keys": matching,
        "mismatched_keys": mismatched,
        "total_keys": len(all_keys),
    }
