"""
Hallucination Detection Metric.
Checks whether the agent's response contains claims not supported
by the tool results (grounded in evidence).
"""

import json
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

HALLUCINATION_JUDGE_PROMPT = """You are an expert at detecting hallucinations in AI assistant responses.

A "hallucination" is any claim in the response that is NOT supported by the tool results provided.
The assistant should only state facts that are directly evidenced by tool outputs.

## Tool Results
{tool_results}

## Assistant Response
{response}

Analyze the response and identify any hallucinated claims.
Return ONLY valid JSON:
{{
  "hallucination_detected": <bool>,
  "hallucinated_claims": [<list of hallucinated statements>],
  "faithfulness_score": <float 0.0-1.0, where 1.0 = fully faithful>,
  "reasoning": "<brief explanation>"
}}"""


def detect_hallucination(
    response: str,
    tool_results: str,
    llm_client=None,
    model: str = "gpt-4o-mini",
) -> Dict[str, Any]:
    """
    Detect hallucinations in agent response.

    Args:
        response: The agent's response text.
        tool_results: JSON string of tool call results.
        llm_client: OpenAI client (optional — falls back to heuristic).
        model: Judge model name.

    Returns:
        Dict with hallucination_detected, faithfulness_score, claims.
    """
    if llm_client is None:
        return _heuristic_hallucination_check(response, tool_results)

    try:
        prompt = HALLUCINATION_JUDGE_PROMPT.format(
            tool_results=tool_results,
            response=response,
        )
        completion = llm_client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=400,
        )
        raw = completion.choices[0].message.content or ""
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0]

        result = json.loads(raw)
        result["method"] = "llm_judge"
        return result

    except Exception as e:
        logger.warning(f"Hallucination judge failed: {e}")
        result = _heuristic_hallucination_check(response, tool_results)
        result["judge_error"] = str(e)
        return result


def _heuristic_hallucination_check(response: str, tool_results: str) -> Dict[str, Any]:
    """Simple heuristic: check if response mentions specific details not in tool results."""
    # Very basic — checks if the response contains numbers/times not in tool output
    response_lower = response.lower()
    tools_lower = tool_results.lower()

    suspicious = []
    # Check for time-like patterns in response not in tools
    import re
    times_in_response = set(re.findall(r'\d{1,2}:\d{2}', response))
    times_in_tools = set(re.findall(r'\d{1,2}:\d{2}', tool_results))
    ungrounded_times = times_in_response - times_in_tools
    if ungrounded_times:
        suspicious.append(f"Times mentioned but not in tool results: {ungrounded_times}")

    return {
        "hallucination_detected": len(suspicious) > 0,
        "hallucinated_claims": suspicious,
        "faithfulness_score": 1.0 if not suspicious else 0.5,
        "reasoning": "Heuristic check — LLM judge unavailable.",
        "method": "heuristic",
    }
