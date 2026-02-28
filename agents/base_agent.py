"""
Base Agent with ReAct (Reasoning + Acting) Loop.
Implements the core agentic AI pattern: Observe → Think → Plan → Act → Reflect.
"""

import logging
import json
import asyncio
from enum import Enum
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Callable
from datetime import datetime

logger = logging.getLogger(__name__)


class AgentState(Enum):
    """Agent execution states."""
    IDLE = "idle"
    OBSERVING = "observing"
    THINKING = "thinking"
    PLANNING = "planning"
    ACTING = "acting"
    REFLECTING = "reflecting"
    RESPONDING = "responding"
    ERROR = "error"
    COMPLETED = "completed"


@dataclass
class ThoughtStep:
    """A single step in the agent's reasoning chain."""
    step_number: int
    state: AgentState
    thought: str
    action: Optional[str] = None
    action_input: Optional[Dict] = None
    observation: Optional[str] = None
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> Dict:
        return {
            "step": self.step_number,
            "state": self.state.value,
            "thought": self.thought,
            "action": self.action,
            "action_input": self.action_input,
            "observation": self.observation,
            "timestamp": self.timestamp,
        }


@dataclass
class AgentResult:
    """Result of an agent execution."""
    success: bool
    response: str
    reasoning_chain: List[ThoughtStep] = field(default_factory=list)
    tool_calls_made: List[Dict] = field(default_factory=list)
    total_steps: int = 0
    execution_time_ms: float = 0.0
    metadata: Dict = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            "success": self.success,
            "response": self.response,
            "reasoning_chain": [s.to_dict() for s in self.reasoning_chain],
            "tool_calls_made": self.tool_calls_made,
            "total_steps": self.total_steps,
            "execution_time_ms": self.execution_time_ms,
            "metadata": self.metadata,
        }


class BaseAgent:
    """
    Base Agent implementing the ReAct (Reasoning + Acting) pattern.

    The agent loop:
    1. OBSERVE  - Receive user input and context
    2. THINK    - Reason about what to do (LLM call)
    3. PLAN     - Break down complex tasks
    4. ACT      - Execute tools/actions
    5. REFLECT  - Check if goal is achieved, iterate if not
    6. RESPOND  - Deliver final answer
    """

    def __init__(
        self,
        name: str = "BaseAgent",
        max_steps: int = 10,
        verbose: bool = True,
    ):
        self.name = name
        self.max_steps = max_steps
        self.verbose = verbose
        self.state = AgentState.IDLE
        self.reasoning_chain: List[ThoughtStep] = []
        self.current_step = 0
        self._state_callbacks: List[Callable] = []

    def on_state_change(self, callback: Callable):
        """Register a callback for state changes."""
        self._state_callbacks.append(callback)

    def _set_state(self, new_state: AgentState):
        """Update agent state and notify callbacks."""
        old_state = self.state
        self.state = new_state
        if self.verbose:
            logger.info(f"[{self.name}] {old_state.value} → {new_state.value}")
        for cb in self._state_callbacks:
            try:
                cb(old_state, new_state)
            except Exception:
                pass

    def _add_thought(
        self,
        thought: str,
        action: Optional[str] = None,
        action_input: Optional[Dict] = None,
        observation: Optional[str] = None,
    ) -> ThoughtStep:
        """Record a reasoning step."""
        self.current_step += 1
        step = ThoughtStep(
            step_number=self.current_step,
            state=self.state,
            thought=thought,
            action=action,
            action_input=action_input,
            observation=observation,
        )
        self.reasoning_chain.append(step)
        if self.verbose:
            logger.info(f"[{self.name}] Step {step.step_number}: {thought[:120]}")
        return step

    async def run(self, user_input: str, context: Optional[Dict] = None) -> AgentResult:
        """
        Execute the full agent loop.

        Args:
            user_input: The user's request
            context: Optional additional context

        Returns:
            AgentResult with response and reasoning chain
        """
        start_time = datetime.now()
        self.reasoning_chain = []
        self.current_step = 0
        context = context or {}

        try:
            # Step 1: OBSERVE
            self._set_state(AgentState.OBSERVING)
            self._add_thought(f"Received user input: '{user_input[:200]}'")

            # Step 2-5: ReAct loop
            response = await self._react_loop(user_input, context)

            # Step 6: RESPOND
            self._set_state(AgentState.RESPONDING)
            self._add_thought(f"Final response ready ({len(response)} chars)")
            self._set_state(AgentState.COMPLETED)

            elapsed = (datetime.now() - start_time).total_seconds() * 1000

            return AgentResult(
                success=True,
                response=response,
                reasoning_chain=self.reasoning_chain,
                tool_calls_made=[
                    s.to_dict()
                    for s in self.reasoning_chain
                    if s.action is not None
                ],
                total_steps=self.current_step,
                execution_time_ms=elapsed,
            )

        except Exception as e:
            self._set_state(AgentState.ERROR)
            self._add_thought(f"Error occurred: {str(e)}")
            elapsed = (datetime.now() - start_time).total_seconds() * 1000
            logger.error(f"[{self.name}] Agent error: {e}", exc_info=True)

            return AgentResult(
                success=False,
                response=f"I encountered an error: {str(e)}",
                reasoning_chain=self.reasoning_chain,
                total_steps=self.current_step,
                execution_time_ms=elapsed,
            )
        finally:
            self._set_state(AgentState.IDLE)

    async def _react_loop(self, user_input: str, context: Dict) -> str:
        """
        The core ReAct reasoning loop. Override in subclasses.

        Args:
            user_input: The user's message
            context: Execution context

        Returns:
            Final response string
        """
        raise NotImplementedError("Subclasses must implement _react_loop")
