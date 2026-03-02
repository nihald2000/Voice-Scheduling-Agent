"""
LLM Eval CLI — Run evaluations from the command line.
=====================================================

Usage:
    # Offline dry-run (no LLM calls, tests framework only):
    python -m evals.run_evals --mode offline

    # Online evaluation against live agent:
    python -m evals.run_evals --mode online

    # Filter by category:
    python -m evals.run_evals --mode online --category schedule_meeting

    # Limit number of cases:
    python -m evals.run_evals --mode online --max-cases 5

    # With LLM-as-judge:
    python -m evals.run_evals --mode online --judge
"""

import argparse
import asyncio
import logging
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from evals.runner import EvalRunner

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("evals")


async def main():
    parser = argparse.ArgumentParser(description="Run LLM evaluations for Voice Scheduling Agent")
    parser.add_argument(
        "--mode",
        choices=["offline", "online"],
        default="offline",
        help="Evaluation mode: offline (dry run) or online (live agent)",
    )
    parser.add_argument(
        "--dataset",
        default="scheduling_eval",
        help="Dataset name (without .json extension)",
    )
    parser.add_argument(
        "--category",
        nargs="*",
        help="Filter to specific categories (e.g. schedule_meeting set_reminder)",
    )
    parser.add_argument(
        "--max-cases",
        type=int,
        default=None,
        help="Maximum number of test cases to run",
    )
    parser.add_argument(
        "--judge",
        action="store_true",
        help="Enable LLM-as-judge for response quality and hallucination metrics",
    )
    parser.add_argument(
        "--judge-model",
        default="gpt-4o-mini",
        help="Model to use for LLM-as-judge (default: gpt-4o-mini)",
    )
    parser.add_argument(
        "--save",
        action="store_true",
        default=True,
        help="Save results to evals/results/ (default: True)",
    )

    args = parser.parse_args()

    # Setup agent for online mode
    agent = None
    llm_client = None

    if args.mode == "online":
        logger.info("Initializing agent for online evaluation...")
        from config.settings import get_settings
        from agents.scheduling_agent import SchedulingAgent

        settings = get_settings()
        agent = SchedulingAgent(settings=settings)
        await agent.initialize()
        logger.info("Agent ready.")

    if args.judge:
        logger.info(f"Enabling LLM-as-judge with model: {args.judge_model}")
        try:
            from openai import OpenAI
            llm_client = OpenAI()
        except Exception as e:
            logger.warning(f"Could not initialize LLM judge: {e}")

    # Create runner
    runner = EvalRunner(
        mode=args.mode,
        agent=agent,
        llm_client=llm_client,
        judge_model=args.judge_model,
    )

    # Run suite
    results = await runner.run_suite(
        dataset_name=args.dataset,
        categories=args.category,
        max_cases=args.max_cases,
    )

    # Print summary
    runner.print_summary(results)

    # Save results
    if args.save:
        path = runner.save_results(results)
        logger.info(f"Results saved to: {path}")


if __name__ == "__main__":
    asyncio.run(main())
