"""
Eval Runner — Orchestrates evaluation runs across datasets and metrics.
Supports both offline (mock) and online (live agent) evaluation modes.
"""

import asyncio
import json
import logging
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from evals.metrics.tool_accuracy import tool_call_accuracy, tool_argument_accuracy
from evals.metrics.response_quality import evaluate_response_quality
from evals.metrics.intent_accuracy import intent_accuracy, intent_from_tool_calls
from evals.metrics.hallucination import detect_hallucination
from evals.metrics.date_parsing import date_parsing_accuracy

logger = logging.getLogger(__name__)

EVAL_DIR = Path(__file__).parent
DATASETS_DIR = EVAL_DIR / "datasets"
RESULTS_DIR = EVAL_DIR / "results"


class EvalRunner:
    """
    Runs evaluation suites against the scheduling agent.

    Modes:
        - offline: Uses pre-recorded agent outputs (no LLM calls).
        - online: Sends inputs to a live agent and evaluates real outputs.

    Usage:
        runner = EvalRunner(mode="online", agent=my_agent)
        results = await runner.run_suite("scheduling")
        runner.save_results(results)
    """

    def __init__(
        self,
        mode: str = "offline",
        agent=None,
        llm_client=None,
        judge_model: str = "gpt-4o-mini",
    ):
        self.mode = mode
        self.agent = agent
        self.llm_client = llm_client
        self.judge_model = judge_model

        os.makedirs(RESULTS_DIR, exist_ok=True)

    def load_dataset(self, name: str) -> List[Dict]:
        """Load a dataset by name from the datasets directory."""
        path = DATASETS_DIR / f"{name}.json"
        if not path.exists():
            raise FileNotFoundError(f"Dataset not found: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    async def run_suite(
        self,
        dataset_name: str = "scheduling_eval",
        categories: Optional[List[str]] = None,
        max_cases: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Run a full evaluation suite.

        Args:
            dataset_name: Name of the dataset file (without .json).
            categories: Filter to specific categories (e.g. ["schedule_meeting"]).
            max_cases: Maximum number of test cases to run.

        Returns:
            Dict with per-case results, aggregate metrics, and metadata.
        """
        dataset = self.load_dataset(dataset_name)

        # Filter by category
        if categories:
            dataset = [tc for tc in dataset if tc.get("category") in categories]

        # Limit
        if max_cases:
            dataset = dataset[:max_cases]

        logger.info(f"Running {len(dataset)} eval cases from '{dataset_name}' ({self.mode} mode)")

        results = []
        start_time = time.time()

        for i, test_case in enumerate(dataset):
            logger.info(f"  [{i+1}/{len(dataset)}] {test_case['id']}: {test_case['input'][:60]}...")
            case_result = await self._evaluate_case(test_case)
            results.append(case_result)

        total_time = time.time() - start_time

        # Aggregate metrics
        aggregates = self._compute_aggregates(results)

        return {
            "suite": dataset_name,
            "mode": self.mode,
            "total_cases": len(results),
            "total_time_seconds": round(total_time, 2),
            "timestamp": datetime.now().isoformat(),
            "aggregates": aggregates,
            "results": results,
        }

    async def _evaluate_case(self, test_case: Dict) -> Dict[str, Any]:
        """Evaluate a single test case."""
        tc_id = test_case["id"]
        user_input = test_case.get("input", "")
        case_start = time.time()

        # Get agent output
        agent_output = await self._get_agent_output(user_input)

        response = agent_output.get("response", "")
        tool_calls = agent_output.get("tool_calls", [])
        reasoning = agent_output.get("reasoning_chain", [])

        # ── Metric 1: Intent Detection ──
        inferred_intent = intent_from_tool_calls(tool_calls)
        intent_result = intent_accuracy(
            expected_intent=test_case.get("expected_intent", "unclear"),
            actual_intent=inferred_intent,
        )

        # ── Metric 2: Tool Call Accuracy ──
        tool_result = tool_call_accuracy(
            expected_tools=test_case.get("expected_tools", []),
            actual_tools=tool_calls,
        )

        # ── Metric 3: Response Quality ──
        quality_result = evaluate_response_quality(
            user_input=user_input,
            response=response,
            tool_results=json.dumps(agent_output.get("tool_results", {})),
            llm_client=self.llm_client,
            model=self.judge_model,
        )

        # ── Metric 4: Response Contains Expected Keywords ──
        expected_contains = test_case.get("expected_response_contains", [])
        contains_result = _check_response_contains(response, expected_contains)

        # ── Metric 5: Hallucination Check ──
        hallucination_result = detect_hallucination(
            response=response,
            tool_results=json.dumps(agent_output.get("tool_results", {})),
            llm_client=self.llm_client,
            model=self.judge_model,
        )

        case_time = time.time() - case_start

        return {
            "id": tc_id,
            "category": test_case.get("category", ""),
            "difficulty": test_case.get("difficulty", ""),
            "input": user_input,
            "agent_response": response[:500],
            "tool_calls_made": tool_calls,
            "metrics": {
                "intent": intent_result,
                "tool_accuracy": tool_result,
                "response_quality": quality_result,
                "response_contains": contains_result,
                "hallucination": hallucination_result,
            },
            "execution_time_seconds": round(case_time, 2),
        }

    async def _get_agent_output(self, user_input: str) -> Dict[str, Any]:
        """Get output from agent (live or mock)."""
        if self.mode == "online" and self.agent:
            try:
                result = await self.agent.process_text(user_input)
                # Extract tool calls from reasoning chain
                tool_calls = []
                tool_results = {}
                for step in result.get("reasoning_chain", []):
                    if step.get("action"):
                        tool_calls.append(step["action"])
                        if step.get("observation"):
                            tool_results[step["action"]] = step["observation"]

                return {
                    "response": result.get("response", ""),
                    "reasoning_chain": result.get("reasoning_chain", []),
                    "tool_calls": tool_calls,
                    "tool_results": tool_results,
                    "success": result.get("success", True),
                }
            except Exception as e:
                logger.error(f"Agent error: {e}")
                return {"response": f"ERROR: {e}", "tool_calls": [], "tool_results": {}}

        # Offline mode: return empty output (evaluates metrics in "dry run")
        return {
            "response": "[offline mode — no agent output]",
            "reasoning_chain": [],
            "tool_calls": [],
            "tool_results": {},
        }

    def _compute_aggregates(self, results: List[Dict]) -> Dict[str, Any]:
        """Compute aggregate metrics across all test cases."""
        if not results:
            return {}

        total = len(results)

        # Intent accuracy
        intent_correct = sum(
            1 for r in results if r["metrics"]["intent"]["match"]
        )

        # Tool accuracy (avg F1)
        tool_f1s = [r["metrics"]["tool_accuracy"]["f1"] for r in results]
        tool_exact = sum(
            1 for r in results if r["metrics"]["tool_accuracy"]["exact_match"]
        )

        # Response quality (avg overall)
        quality_scores = [
            r["metrics"]["response_quality"].get("overall", 3.0) for r in results
        ]

        # Contains check
        contains_scores = [
            r["metrics"]["response_contains"]["score"] for r in results
        ]

        # Hallucination rate
        hallucinations = sum(
            1 for r in results
            if r["metrics"]["hallucination"].get("hallucination_detected", False)
        )

        # By difficulty
        by_difficulty = {}
        for r in results:
            diff = r.get("difficulty", "unknown")
            if diff not in by_difficulty:
                by_difficulty[diff] = {"total": 0, "intent_correct": 0, "tool_exact": 0}
            by_difficulty[diff]["total"] += 1
            if r["metrics"]["intent"]["match"]:
                by_difficulty[diff]["intent_correct"] += 1
            if r["metrics"]["tool_accuracy"]["exact_match"]:
                by_difficulty[diff]["tool_exact"] += 1

        # By category
        by_category = {}
        for r in results:
            cat = r.get("category", "unknown")
            if cat not in by_category:
                by_category[cat] = {"total": 0, "intent_correct": 0}
            by_category[cat]["total"] += 1
            if r["metrics"]["intent"]["match"]:
                by_category[cat]["intent_correct"] += 1

        return {
            "intent_accuracy": round(intent_correct / total, 4),
            "tool_call_f1_avg": round(sum(tool_f1s) / total, 4),
            "tool_call_exact_match": round(tool_exact / total, 4),
            "response_quality_avg": round(sum(quality_scores) / total, 2),
            "response_contains_avg": round(sum(contains_scores) / total, 4),
            "hallucination_rate": round(hallucinations / total, 4),
            "avg_execution_time": round(
                sum(r["execution_time_seconds"] for r in results) / total, 2
            ),
            "by_difficulty": by_difficulty,
            "by_category": by_category,
        }

    def save_results(self, results: Dict, filename: Optional[str] = None):
        """Save evaluation results to a JSON file."""
        if filename is None:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"eval_{results.get('suite', 'unknown')}_{ts}.json"

        path = RESULTS_DIR / filename
        with open(path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, default=str)

        logger.info(f"Results saved to {path}")
        return str(path)

    def print_summary(self, results: Dict):
        """Print a human-readable summary of eval results."""
        agg = results.get("aggregates", {})
        print("\n" + "=" * 60)
        print(f"  📊 EVAL RESULTS — {results.get('suite', 'unknown')}")
        print(f"  Mode: {results.get('mode')} | Cases: {results.get('total_cases')}")
        print(f"  Time: {results.get('total_time_seconds', 0):.1f}s")
        print("=" * 60)
        print(f"  🎯 Intent Accuracy:     {agg.get('intent_accuracy', 0):.1%}")
        print(f"  🔧 Tool Call F1 (avg):  {agg.get('tool_call_f1_avg', 0):.1%}")
        print(f"  🔧 Tool Exact Match:    {agg.get('tool_call_exact_match', 0):.1%}")
        print(f"  ⭐ Response Quality:     {agg.get('response_quality_avg', 0):.1f}/5.0")
        print(f"  📝 Contains Keywords:   {agg.get('response_contains_avg', 0):.1%}")
        print(f"  🚨 Hallucination Rate:  {agg.get('hallucination_rate', 0):.1%}")
        print(f"  ⏱️  Avg Latency:         {agg.get('avg_execution_time', 0):.2f}s")

        # By category
        by_cat = agg.get("by_category", {})
        if by_cat:
            print("\n  📂 By Category:")
            for cat, data in sorted(by_cat.items()):
                acc = data["intent_correct"] / data["total"] if data["total"] else 0
                print(f"     {cat:30s}  {acc:.0%} ({data['intent_correct']}/{data['total']})")

        print("=" * 60 + "\n")


def _check_response_contains(
    response: str, expected_keywords: List[str]
) -> Dict[str, Any]:
    """Check if response contains expected keywords (case-insensitive)."""
    if not expected_keywords:
        return {"score": 1.0, "found": [], "missing": []}

    response_lower = response.lower()
    found = [kw for kw in expected_keywords if kw.lower() in response_lower]
    missing = [kw for kw in expected_keywords if kw.lower() not in response_lower]

    return {
        "score": len(found) / len(expected_keywords),
        "found": found,
        "missing": missing,
    }
