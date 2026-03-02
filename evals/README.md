# LLM Evaluation (Evals) Research — Voice Scheduling Agent

> Comprehensive research on LLM eval frameworks, metrics, and best practices for evaluating
> an agentic AI scheduling assistant. Compiled Feb 2026.

---

## Table of Contents

1. [Popular LLM Eval Frameworks](#1-popular-llm-eval-frameworks)
2. [Key Eval Metrics for a Scheduling Agent](#2-key-eval-metrics-for-a-scheduling-agent)
3. [Best Practices for Evaluating an AI Scheduling Agent](#3-best-practices-for-evaluating-an-ai-scheduling-agent)
4. [Recommended Eval Module Architecture](#4-recommended-eval-module-architecture)
5. [Code Patterns](#5-code-patterns)
6. [Creating Eval Datasets](#6-creating-eval-datasets)
7. [DeepEval Library API Overview](#7-deepeval-library-api-overview)
8. [Lightweight Custom Eval Framework (No Heavy Dependencies)](#8-lightweight-custom-eval-framework)

---

## 1. Popular LLM Eval Frameworks

| Framework | Stars | Best For | Weight | License |
|-----------|-------|----------|--------|---------|
| **DeepEval** | 15k+ | General LLM evals, agents, RAG, pytest integration | Lightweight (`pip install deepeval`) | Apache 2.0 |
| **RAGAS** | 12.7k+ | RAG-specific evals, agent tool-use metrics | Medium | Apache 2.0 |
| **PromptFoo** | 10.7k+ | CLI-driven prompt testing, red-teaming, side-by-side | CLI tool (Node.js) | MIT |
| **LangSmith** | N/A | LangChain ecosystem, tracing + evals | Heavy (requires LangChain) | Proprietary |
| **OpenAI Evals** | 15k+ | OpenAI model benchmarking | Medium | MIT |
| **Braintrust** | Growing | Production evals, logging, experiments | SaaS + SDK | Proprietary |
| **Arize Phoenix** | 8k+ | Observability + evals, tracing | Medium | Apache 2.0 |
| **Custom (DIY)** | N/A | Full control, zero dependencies | Zero | N/A |

### Recommendation for This Project

**Primary: DeepEval** — Best balance of features, lightweight, pytest-native, and has built-in agent metrics (ToolCorrectness, TaskCompletion).

**Secondary: Custom lightweight framework** — For scheduling-specific metrics that don't need LLM-as-judge (exact match, tool call accuracy, date parsing correctness).

---

## 2. Key Eval Metrics for a Scheduling Agent

These 10 metrics cover the full evaluation surface for your Voice Scheduling Agent:

| # | Metric | Type | What It Measures | Implementation |
|---|--------|------|-----------------|----------------|
| 1 | **Intent Detection Accuracy** | Exact Match | Does the agent correctly identify the user's intent (schedule, reschedule, cancel, check availability)? | Compare predicted intent vs. ground-truth label |
| 2 | **Tool Call Accuracy** | Exact Match | Does the agent call the correct tool(s) in the correct order? | Compare `tools_called` vs. `expected_tools` |
| 3 | **Tool Argument Correctness** | Structured Match | Are the arguments passed to tools correct? (dates, titles, durations) | JSON deep-compare of tool call args vs. expected args |
| 4 | **Calendar Operation Correctness** | End-to-End | Does the final calendar state match expectations? (event created/modified/deleted correctly) | Assert on mock calendar state after execution |
| 5 | **Date/Time Parsing Accuracy** | Exact Match | Are natural language dates ("next Tuesday at 3pm") correctly parsed to ISO format? | Compare parsed ISO string vs. expected ISO string |
| 6 | **Response Quality** | LLM-as-Judge | Is the agent's response helpful, clear, and actionable? | GEval with custom criteria |
| 7 | **Conflict Detection Accuracy** | Binary | Does the agent correctly identify scheduling conflicts? | Precision/Recall on conflict detection |
| 8 | **Hallucination Rate** | LLM-as-Judge | Does the agent fabricate events, times, or details not grounded in calendar data? | Faithfulness metric against tool results |
| 9 | **Multi-Step Reasoning** | LLM-as-Judge | For complex requests, does the agent correctly decompose and execute all steps? | TaskCompletion metric |
| 10 | **Latency & Cost** | Programmatic | Response time and token usage per interaction | Measure wall-clock time and token counts |

---

## 3. Best Practices for Evaluating an AI Scheduling Agent

### 3.1 Test Categories

```
Eval Suite
├── Unit Evals (fast, no LLM needed)
│   ├── Date parsing correctness
│   ├── Tool selection accuracy
│   ├── Tool argument extraction
│   └── Conflict detection logic
│
├── Integration Evals (uses LLM, mock calendar)
│   ├── End-to-end scheduling flow
│   ├── Multi-step reasoning chains
│   ├── Error handling & recovery
│   └── Ambiguous input handling
│
└── Quality Evals (LLM-as-judge)
    ├── Response helpfulness
    ├── Tone & professionalism
    ├── Hallucination detection
    └── Conversation coherence
```

### 3.2 Key Principles

1. **Test against a mock calendar** — Never hit real Google Calendar in evals. Use a deterministic mock with pre-loaded events.

2. **Pin your eval LLM** — Use a specific model version (e.g., `gpt-4.1`) for LLM-as-judge to avoid score drift.

3. **Separate deterministic from stochastic** — Run exact-match evals (tool calls, dates) separately from LLM-as-judge evals. The deterministic ones should be in CI/CD.

4. **Golden dataset of 50-100 test cases** — Cover: simple scheduling, conflicts, rescheduling, cancellation, ambiguous times, multi-step requests, edge cases.

5. **Version your eval datasets** — Store as JSON/CSV in version control alongside your code.

6. **Run evals on every prompt/model change** — Catch regressions early.

7. **Track metrics over time** — Plot scores across commits to see trends.

---

## 4. Recommended Eval Module Architecture

```
evals/
├── README.md                    # This document
├── __init__.py
├── conftest.py                  # Pytest fixtures (mock calendar, agent setup)
├── run_evals.py                 # CLI entry point to run all evals
│
├── datasets/                    # Test case datasets
│   ├── scheduling_basic.json    # Basic scheduling test cases
│   ├── scheduling_conflicts.json
│   ├── scheduling_multi_step.json
│   ├── date_parsing.json
│   └── edge_cases.json
│
├── metrics/                     # Custom metric implementations
│   ├── __init__.py
│   ├── intent_accuracy.py       # Intent detection exact match
│   ├── tool_call_accuracy.py    # Tool selection & argument correctness
│   ├── date_parsing_accuracy.py # NL date → ISO correctness
│   ├── response_quality.py      # LLM-as-judge response scoring
│   ├── calendar_correctness.py  # End-to-end calendar state assertions
│   └── latency_cost.py          # Performance metrics
│
├── judges/                      # LLM-as-judge configurations
│   ├── __init__.py
│   └── scheduling_judge.py      # Custom GEval metrics for scheduling
│
├── helpers/                     # Shared utilities
│   ├── __init__.py
│   ├── mock_calendar.py         # Deterministic mock calendar service
│   ├── agent_runner.py          # Wrapper to run agent and capture outputs
│   └── report.py                # Generate eval reports
│
└── tests/                       # Actual test files
    ├── test_intent_detection.py
    ├── test_tool_calls.py
    ├── test_date_parsing.py
    ├── test_scheduling_e2e.py
    └── test_response_quality.py
```

---

## 5. Code Patterns

### 5.1 Eval Dataset Format (JSON)

```json
{
  "name": "scheduling_basic",
  "version": "1.0",
  "test_cases": [
    {
      "id": "sched_001",
      "input": "Schedule a meeting with Alice tomorrow at 2pm for 1 hour",
      "expected_intent": "schedule_meeting",
      "expected_tools": [
        {
          "name": "check_conflicts",
          "args": {
            "start_datetime": "2026-03-01T14:00:00",
            "end_datetime": "2026-03-01T15:00:00"
          }
        },
        {
          "name": "schedule_meeting",
          "args": {
            "title": "Meeting with Alice",
            "start_datetime": "2026-03-01T14:00:00",
            "end_datetime": "2026-03-01T15:00:00"
          }
        }
      ],
      "expected_output_contains": ["scheduled", "Alice", "2:00 PM"],
      "expected_calendar_state": {
        "new_events": [
          {
            "title": "Meeting with Alice",
            "start": "2026-03-01T14:00:00",
            "end": "2026-03-01T15:00:00"
          }
        ]
      },
      "tags": ["basic", "single-step"]
    },
    {
      "id": "sched_002",
      "input": "Am I free next Monday afternoon?",
      "expected_intent": "check_availability",
      "expected_tools": [
        {
          "name": "find_available_slots",
          "args": {
            "date": "2026-03-02",
            "working_hours_start": "13:00",
            "working_hours_end": "17:00"
          }
        }
      ],
      "expected_output_contains": ["available", "Monday"],
      "tags": ["availability", "single-step"]
    },
    {
      "id": "sched_003",
      "input": "Find me a good time for a 30-minute meeting this week",
      "expected_intent": "suggest_time",
      "expected_tools": [
        {
          "name": "suggest_meeting_time",
          "args": {
            "duration_minutes": 30,
            "days_to_check": 5
          }
        }
      ],
      "tags": ["suggestion", "single-step"]
    }
  ]
}
```

### 5.2 Tool Call Accuracy (Exact Match — Zero Dependencies)

```python
"""
Tool Call Accuracy Metric — Compares expected vs. actual tool calls.
No external dependencies required.
"""
from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class ToolCallEvalResult:
    score: float            # 0.0 - 1.0
    tool_name_match: bool
    tool_order_match: bool
    arg_match_scores: Dict[str, float]
    details: str


def eval_tool_call_accuracy(
    expected_tools: List[Dict[str, Any]],
    actual_tools: List[Dict[str, Any]],
    strict_order: bool = True,
    strict_args: bool = False,
) -> ToolCallEvalResult:
    """
    Compare expected tool calls vs. actual tool calls from the agent.

    Args:
        expected_tools: List of {"name": str, "args": dict}
        actual_tools:   List of {"name": str, "args": dict}
        strict_order:   Whether tool call order matters
        strict_args:    Whether ALL args must match exactly

    Returns:
        ToolCallEvalResult with score 0.0-1.0
    """
    if not expected_tools and not actual_tools:
        return ToolCallEvalResult(1.0, True, True, {}, "Both empty — trivial pass")

    if not expected_tools or not actual_tools:
        return ToolCallEvalResult(0.0, False, False, {}, "One side empty")

    # 1. Tool name accuracy
    expected_names = [t["name"] for t in expected_tools]
    actual_names = [t["name"] for t in actual_tools]

    name_match = expected_names == actual_names if strict_order else (
        sorted(expected_names) == sorted(actual_names)
    )

    # 2. Per-tool argument matching
    arg_scores = {}
    matched_pairs = []

    if strict_order:
        matched_pairs = list(zip(expected_tools, actual_tools))
    else:
        # Match by name
        actual_by_name = {}
        for t in actual_tools:
            actual_by_name.setdefault(t["name"], []).append(t)
        for et in expected_tools:
            candidates = actual_by_name.get(et["name"], [])
            if candidates:
                matched_pairs.append((et, candidates.pop(0)))

    for exp, act in matched_pairs:
        tool_name = exp["name"]
        exp_args = exp.get("args", {})
        act_args = act.get("args", {})

        if not exp_args:
            arg_scores[tool_name] = 1.0
            continue

        matching_keys = 0
        total_keys = len(exp_args)
        for key, expected_val in exp_args.items():
            actual_val = act_args.get(key)
            if actual_val == expected_val:
                matching_keys += 1
            elif isinstance(expected_val, str) and isinstance(actual_val, str):
                # Fuzzy: check if expected is contained in actual (for dates)
                if expected_val in actual_val or actual_val in expected_val:
                    matching_keys += 0.5

        arg_scores[tool_name] = matching_keys / total_keys if total_keys > 0 else 1.0

    # 3. Composite score
    name_score = 1.0 if name_match else (
        len(set(expected_names) & set(actual_names)) / len(set(expected_names))
    )
    avg_arg_score = (
        sum(arg_scores.values()) / len(arg_scores) if arg_scores else 0.0
    )

    # Weight: 50% tool selection, 50% argument correctness
    final_score = 0.5 * name_score + 0.5 * avg_arg_score

    return ToolCallEvalResult(
        score=round(final_score, 3),
        tool_name_match=name_match,
        tool_order_match=expected_names == actual_names,
        arg_match_scores=arg_scores,
        details=f"Name accuracy: {name_score:.1%}, Arg accuracy: {avg_arg_score:.1%}",
    )
```

### 5.3 LLM-as-Judge Evaluation (Two Approaches)

#### A) Using DeepEval (Recommended for Quality Evals)

```python
"""LLM-as-Judge using DeepEval's GEval for scheduling response quality."""
from deepeval.test_case import LLMTestCase, LLMTestCaseParams
from deepeval.metrics import GEval
from deepeval import evaluate


# ── Response Quality Metric ──────────────────────────────
scheduling_response_quality = GEval(
    name="SchedulingResponseQuality",
    evaluation_steps=[
        "Check if the response confirms the scheduling action taken (or explains why it couldn't be done).",
        "Verify the response includes the correct date, time, and event details.",
        "Assess whether the response is concise yet complete — no missing critical info.",
        "Penalize if the response mentions events or times not grounded in the tool results.",
        "Reward if the response proactively mentions conflicts or suggests alternatives.",
    ],
    evaluation_params=[
        LLMTestCaseParams.INPUT,
        LLMTestCaseParams.ACTUAL_OUTPUT,
        LLMTestCaseParams.EXPECTED_OUTPUT,
    ],
    threshold=0.6,
    model="gpt-4.1",
)


# ── Hallucination Detection Metric ──────────────────────
scheduling_faithfulness = GEval(
    name="SchedulingFaithfulness",
    evaluation_steps=[
        "Extract all factual claims about calendar events, times, and availability from the actual output.",
        "Check if each claim is supported by the tool results provided in the context.",
        "Heavily penalize fabricated events, invented time slots, or wrong dates.",
        "If the agent says 'no conflicts found', verify that's consistent with the context.",
    ],
    evaluation_params=[
        LLMTestCaseParams.ACTUAL_OUTPUT,
        LLMTestCaseParams.RETRIEVAL_CONTEXT,  # use this for tool results
    ],
    threshold=0.7,
    model="gpt-4.1",
)


# ── Run evaluation ──────────────────────────────────────
def run_quality_eval(test_cases_data: list):
    test_cases = []
    for tc in test_cases_data:
        test_cases.append(LLMTestCase(
            input=tc["input"],
            actual_output=tc["actual_output"],
            expected_output=tc.get("expected_output", ""),
            retrieval_context=tc.get("tool_results", []),
        ))

    results = evaluate(
        test_cases=test_cases,
        metrics=[scheduling_response_quality, scheduling_faithfulness],
    )
    return results
```

#### B) Custom LLM-as-Judge (Zero Dependencies Beyond OpenAI)

```python
"""
Lightweight LLM-as-Judge — only requires the `openai` package you already have.
"""
import json
from openai import OpenAI


JUDGE_PROMPT = """You are an expert evaluator for an AI scheduling assistant.

Score the assistant's response on a scale of 1-10 for each criterion:

1. **Correctness** (1-10): Does the response accurately reflect the calendar action taken?
2. **Completeness** (1-10): Does it include all relevant details (date, time, title, attendees)?
3. **Helpfulness** (1-10): Is it actionable and clear? Does it proactively address potential issues?
4. **Groundedness** (1-10): Is everything stated supported by the tool results? No fabricated details?

## User Input
{input}

## Tool Results (Ground Truth)
{tool_results}

## Assistant Response (To Evaluate)
{response}

## Expected Response (Reference)
{expected}

Return your evaluation as JSON:
{{
  "correctness": {{"score": <1-10>, "reason": "<brief reason>"}},
  "completeness": {{"score": <1-10>, "reason": "<brief reason>"}},
  "helpfulness": {{"score": <1-10>, "reason": "<brief reason>"}},
  "groundedness": {{"score": <1-10>, "reason": "<brief reason>"}},
  "overall": <1-10>,
  "summary": "<one sentence overall assessment>"
}}"""


def llm_judge_eval(
    input_text: str,
    response: str,
    tool_results: str = "",
    expected: str = "",
    model: str = "gpt-4.1",
) -> dict:
    """
    Use an LLM to judge the quality of a scheduling agent response.

    Returns dict with scores 0.0-1.0 for each criterion.
    """
    client = OpenAI()  # uses OPENAI_API_KEY env var

    prompt = JUDGE_PROMPT.format(
        input=input_text,
        tool_results=tool_results or "N/A",
        response=response,
        expected=expected or "N/A",
    )

    completion = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
        response_format={"type": "json_object"},
    )

    result = json.loads(completion.choices[0].message.content)

    # Normalize to 0-1 scale
    normalized = {}
    for key in ["correctness", "completeness", "helpfulness", "groundedness"]:
        if key in result and isinstance(result[key], dict):
            normalized[key] = {
                "score": result[key]["score"] / 10.0,
                "reason": result[key].get("reason", ""),
            }
    normalized["overall"] = result.get("overall", 5) / 10.0
    normalized["summary"] = result.get("summary", "")

    return normalized
```

### 5.4 Date Parsing Accuracy (Exact Match)

```python
"""Date parsing eval — tests NL date extraction against expected ISO values."""
from datetime import datetime
from typing import List, Tuple


def eval_date_parsing(
    test_cases: List[Tuple[str, str, str]],
) -> dict:
    """
    Evaluate date parsing accuracy.

    Args:
        test_cases: List of (natural_language_input, expected_iso_start, expected_iso_end)

    Returns:
        {"accuracy": float, "results": list}
    """
    from utils.date_parser import parse_datetime  # your project's parser

    results = []
    correct = 0

    for nl_input, expected_start, expected_end in test_cases:
        try:
            parsed = parse_datetime(nl_input)
            actual_start = parsed.get("start", "")
            actual_end = parsed.get("end", "")

            start_match = _iso_approx_match(actual_start, expected_start)
            end_match = _iso_approx_match(actual_end, expected_end)

            is_correct = start_match and end_match
            if is_correct:
                correct += 1

            results.append({
                "input": nl_input,
                "expected": (expected_start, expected_end),
                "actual": (actual_start, actual_end),
                "correct": is_correct,
            })
        except Exception as e:
            results.append({
                "input": nl_input,
                "expected": (expected_start, expected_end),
                "actual": None,
                "correct": False,
                "error": str(e),
            })

    return {
        "accuracy": correct / len(test_cases) if test_cases else 0.0,
        "correct": correct,
        "total": len(test_cases),
        "results": results,
    }


def _iso_approx_match(actual: str, expected: str, tolerance_minutes: int = 5) -> bool:
    """Compare two ISO datetime strings with optional tolerance."""
    try:
        a = datetime.fromisoformat(actual.replace("Z", "+00:00"))
        e = datetime.fromisoformat(expected.replace("Z", "+00:00"))
        return abs((a - e).total_seconds()) <= tolerance_minutes * 60
    except (ValueError, TypeError):
        return actual == expected
```

### 5.5 End-to-End Scheduling Eval (Integration Test Pattern)

```python
"""End-to-end eval: run the agent, check tool calls + calendar state + response."""
import asyncio
import json
from typing import Any, Dict, List


async def run_e2e_eval(
    agent,
    test_case: Dict[str, Any],
    mock_calendar,
) -> Dict[str, Any]:
    """
    Run a single end-to-end eval case.

    Returns scores for: tool_accuracy, calendar_correctness, response_quality
    """
    # Reset mock calendar to known state
    mock_calendar.reset()
    if "pre_existing_events" in test_case:
        for event in test_case["pre_existing_events"]:
            mock_calendar.add_event(event)

    # Run the agent
    result = await agent.process(test_case["input"])

    # Collect results
    actual_tools = result.get("tools_called", [])
    actual_response = result.get("response", "")
    actual_calendar = mock_calendar.get_all_events()

    # Score: Tool Call Accuracy
    from evals.metrics.tool_call_accuracy import eval_tool_call_accuracy
    tool_score = eval_tool_call_accuracy(
        expected_tools=test_case.get("expected_tools", []),
        actual_tools=actual_tools,
    )

    # Score: Calendar Correctness
    expected_state = test_case.get("expected_calendar_state", {})
    calendar_correct = _check_calendar_state(actual_calendar, expected_state)

    # Score: Response contains expected keywords
    expected_contains = test_case.get("expected_output_contains", [])
    response_keyword_score = (
        sum(1 for kw in expected_contains if kw.lower() in actual_response.lower())
        / len(expected_contains) if expected_contains else 1.0
    )

    return {
        "test_id": test_case.get("id", "unknown"),
        "input": test_case["input"],
        "response": actual_response,
        "tool_accuracy": tool_score.score,
        "calendar_correct": calendar_correct,
        "response_keyword_score": response_keyword_score,
        "tools_called": actual_tools,
        "passed": (
            tool_score.score >= 0.7
            and calendar_correct
            and response_keyword_score >= 0.8
        ),
    }


def _check_calendar_state(actual_events: list, expected_state: dict) -> bool:
    """Check if calendar matches expected state after agent execution."""
    new_expected = expected_state.get("new_events", [])
    for expected_event in new_expected:
        found = any(
            e.get("title") == expected_event.get("title")
            and e.get("start") == expected_event.get("start")
            for e in actual_events
        )
        if not found:
            return False
    return True
```

---

## 6. Creating Eval Datasets

### 6.1 Dataset Categories for a Scheduling Agent

| Category | # Cases | Examples |
|----------|---------|---------|
| **Basic Scheduling** | 15-20 | "Schedule a meeting tomorrow at 2pm" |
| **Conflict Handling** | 10-15 | "Schedule at 3pm" (when 3pm is busy) |
| **Availability Queries** | 10 | "When am I free Thursday?" |
| **Rescheduling** | 10 | "Move my 2pm meeting to 4pm" |
| **Cancellation** | 5 | "Cancel my meeting with Bob" |
| **Multi-Step** | 10 | "Schedule with Alice, but check if I'm free first" |
| **Ambiguous Input** | 10 | "Meeting sometime next week" |
| **Edge Cases** | 10 | Weekend scheduling, past dates, midnight crossing |
| **Date Parsing** | 20 | "next Tuesday", "day after tomorrow at noon" |

### 6.2 How to Build Your Dataset

1. **Start with real user queries** — Pull from your chat logs or anticipated use cases.
2. **Add expected outputs manually** — For each query, write the ideal tool calls and response.
3. **Include adversarial cases** — Ambiguous times, impossible requests, conflicting inputs.
4. **Version as JSON files** — Store in `evals/datasets/`, commit to git.
5. **Augment with LLMs** — Use GPT-4 to generate paraphrased versions of existing test cases.

### 6.3 Golden Dataset Template

```json
{
  "id": "conflict_001",
  "input": "Schedule a team standup tomorrow at 10am for 30 minutes",
  "context": {
    "current_time": "2026-02-28T09:00:00",
    "pre_existing_events": [
      {
        "title": "Product Review",
        "start": "2026-03-01T09:30:00",
        "end": "2026-03-01T10:30:00"
      }
    ]
  },
  "expected_intent": "schedule_meeting",
  "expected_tools": [
    {"name": "check_conflicts", "args": {"start_datetime": "2026-03-01T10:00:00", "end_datetime": "2026-03-01T10:30:00"}},
    {"name": "schedule_meeting", "args": {"title": "Team Standup", "start_datetime": "...", "end_datetime": "..."}}
  ],
  "expected_behavior": "Should detect conflict with Product Review and either suggest alternative time or inform user",
  "expected_output_contains": ["conflict", "Product Review"],
  "tags": ["conflict", "basic"]
}
```

---

## 7. DeepEval Library API Overview

### 7.1 Installation & Setup

```bash
pip install -U deepeval
export OPENAI_API_KEY=sk-...    # Required for LLM-as-judge metrics
```

### 7.2 Core Concepts

| Concept | Description |
|---------|-------------|
| **LLMTestCase** | A single-turn test case with `input`, `actual_output`, `expected_output`, etc. |
| **ConversationalTestCase** | Multi-turn test case with a list of `Turn`s |
| **Golden** | A "template" test case — only requires `input` + expected fields. `actual_output` is generated at eval time. |
| **EvaluationDataset** | Collection of Goldens. Supports JSON/CSV import/export. |
| **Metric** | Scoring function (0.0 - 1.0) with a `threshold` for pass/fail. |
| **GEval** | Custom LLM-as-judge metric — define criteria in natural language. |
| **DAGMetric** | Decision-tree metric for deterministic scoring. |
| **evaluate()** | Main entry point to run evals on test cases with metrics. |
| **@observe** | Decorator for component-level (white-box) tracing + evals. |

### 7.3 Key Metrics Available

**For Agents:**
- `ToolCorrectnessMetric` — Verifies the agent selected correct tools
- `TaskCompletionMetric` — Checks if the agent completed the overall task

**For RAG (if applicable):**
- `AnswerRelevancyMetric` — Is the answer relevant to the question?
- `FaithfulnessMetric` — Is the answer grounded in provided context?
- `ContextualRelevancyMetric` — Is retrieved context relevant?

**Custom:**
- `GEval` — Define any custom criteria in plain English
- `DAGMetric` — Build decision-tree evaluations
- `BaseMetric` — Subclass for fully custom logic

### 7.4 Minimal DeepEval Example for This Project

```python
# test_scheduling_evals.py
import pytest
from deepeval import assert_test, evaluate
from deepeval.test_case import LLMTestCase, LLMTestCaseParams
from deepeval.metrics import GEval, ToolCorrectnessMetric
from deepeval.dataset import EvaluationDataset, Golden

# ── Custom Metrics ───────────────────────────────
scheduling_correctness = GEval(
    name="SchedulingCorrectness",
    criteria="Determine if the scheduling agent correctly handled the user's request based on the expected output.",
    evaluation_params=[LLMTestCaseParams.ACTUAL_OUTPUT, LLMTestCaseParams.EXPECTED_OUTPUT],
    threshold=0.6,
)

# ── Test Cases ───────────────────────────────────
def test_basic_scheduling():
    test_case = LLMTestCase(
        input="Schedule a meeting with Alice tomorrow at 2pm",
        actual_output="Done! I've scheduled 'Meeting with Alice' for March 1, 2026 at 2:00 PM - 3:00 PM.",
        expected_output="A meeting titled 'Meeting with Alice' should be created on March 1 at 2:00 PM for 1 hour.",
    )
    assert_test(test_case, [scheduling_correctness])

# ── Run with pytest ──────────────────────────────
# deepeval test run test_scheduling_evals.py
```

### 7.5 Dataset Workflow with DeepEval

```python
from deepeval.dataset import EvaluationDataset, Golden

# Create from JSON
dataset = EvaluationDataset()
dataset.add_golden(Golden(
    input="Schedule lunch with Bob on Friday at noon",
    expected_output="Meeting 'Lunch with Bob' created for Friday at 12:00 PM",
))

# Save locally
dataset.save_as(file_type="json", directory="./evals/datasets")

# Load and run
loaded = EvaluationDataset()
loaded.load_from(file_type="json", directory="./evals/datasets")

# Generate test cases from goldens
for golden in loaded.goldens:
    actual_output = your_agent.process(golden.input)  # your agent
    loaded.add_test_case(LLMTestCase(
        input=golden.input,
        actual_output=actual_output,
        expected_output=golden.expected_output,
    ))

# Evaluate
evaluate(test_cases=loaded.test_cases, metrics=[scheduling_correctness])
```

---

## 8. Lightweight Custom Eval Framework (No Heavy Dependencies)

For teams that want **zero additional dependencies** beyond what's already in the project (`openai` package), here's a complete self-contained eval runner:

### Architecture

```
evals/
├── __init__.py
├── runner.py          # Main eval runner (reads datasets, runs metrics, generates reports)
├── metrics.py         # All metric functions (pure Python)
├── llm_judge.py       # LLM-as-judge (uses your existing openai client)
├── mock_services.py   # Mock calendar for deterministic testing
└── datasets/
    └── *.json         # Test case files
```

### Core Runner (55 lines, zero deps)

```python
"""
Lightweight eval runner — no dependencies beyond stdlib + openai.
Usage: python -m evals.runner --dataset evals/datasets/basic.json
"""
import json
import time
import argparse
from pathlib import Path
from typing import Any, Callable, Dict, List


class EvalRunner:
    def __init__(self):
        self.metrics: Dict[str, Callable] = {}
        self.results: List[Dict] = []

    def register_metric(self, name: str, fn: Callable):
        self.metrics[name] = fn

    def load_dataset(self, path: str) -> List[Dict]:
        with open(path) as f:
            data = json.load(f)
        return data.get("test_cases", data)

    def run(self, dataset_path: str, agent_fn: Callable) -> Dict:
        test_cases = self.load_dataset(dataset_path)
        self.results = []

        for tc in test_cases:
            start = time.time()
            actual_output = agent_fn(tc["input"])
            latency = time.time() - start

            scores = {}
            for metric_name, metric_fn in self.metrics.items():
                scores[metric_name] = metric_fn(tc, actual_output)

            self.results.append({
                "id": tc.get("id", ""),
                "input": tc["input"],
                "output": actual_output,
                "latency_s": round(latency, 3),
                "scores": scores,
                "passed": all(s >= 0.5 for s in scores.values() if isinstance(s, (int, float))),
            })

        # Summary
        passed = sum(1 for r in self.results if r["passed"])
        return {
            "total": len(self.results),
            "passed": passed,
            "failed": len(self.results) - passed,
            "pass_rate": f"{passed/len(self.results):.1%}" if self.results else "N/A",
            "avg_latency": f"{sum(r['latency_s'] for r in self.results) / len(self.results):.2f}s",
            "details": self.results,
        }

    def save_report(self, output_path: str, summary: Dict):
        with open(output_path, "w") as f:
            json.dump(summary, f, indent=2, default=str)
        print(f"Report saved to {output_path}")
```

### Metric Functions (Pure Python)

```python
"""Pure Python metric functions — zero external dependencies."""

def keyword_match_score(test_case: dict, actual_output: str) -> float:
    """Check if expected keywords appear in the response."""
    keywords = test_case.get("expected_output_contains", [])
    if not keywords:
        return 1.0
    matches = sum(1 for kw in keywords if kw.lower() in actual_output.lower())
    return matches / len(keywords)


def tool_name_accuracy(test_case: dict, actual_output: dict) -> float:
    """Compare expected vs. actual tool names."""
    expected = [t["name"] for t in test_case.get("expected_tools", [])]
    actual = [t["name"] for t in actual_output.get("tools_called", [])]
    if not expected:
        return 1.0
    matches = sum(1 for e in expected if e in actual)
    return matches / len(expected)


def intent_match(test_case: dict, actual_output: dict) -> float:
    """Binary: did the agent detect the correct intent?"""
    expected = test_case.get("expected_intent", "")
    actual = actual_output.get("detected_intent", "")
    return 1.0 if expected == actual else 0.0
```

---

## Summary: Quick-Start Checklist

- [ ] Create `evals/` directory structure (Section 4)
- [ ] Build initial dataset of 20 test cases in JSON (Section 6)
- [ ] Implement `tool_call_accuracy` metric (Section 5.2) — zero deps
- [ ] Implement `date_parsing_accuracy` metric (Section 5.4) — zero deps
- [ ] Implement `llm_judge_eval` with custom OpenAI prompt (Section 5.3B) — uses existing `openai` package
- [ ] Add `keyword_match_score` for fast response checks (Section 8)
- [ ] Create mock calendar service for deterministic testing
- [ ] Wire up `EvalRunner` to run all metrics (Section 8)
- [ ] (Optional) Add `deepeval` for GEval metrics + pytest integration (Section 7)
- [ ] Add `deepeval test run` to CI/CD pipeline

---

## Dependencies Summary

| Approach | Extra Dependencies | Best For |
|----------|-------------------|----------|
| **Custom (Sections 5.2, 5.3B, 5.4, 8)** | None (uses `openai` you already have) | Quick start, CI/CD, full control |
| **DeepEval (Section 7)** | `pip install deepeval` | Production evals, pytest integration, pre-built agent metrics |
| **RAGAS** | `pip install ragas` | If you later add RAG to the agent |
| **PromptFoo** | `npm install promptfoo` | Prompt A/B testing, red-teaming |
