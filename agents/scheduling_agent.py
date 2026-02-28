"""
Scheduling Agent - The core agentic AI with full ReAct loop.
Combines LLM reasoning, tool execution, memory, and planning
into a complete autonomous scheduling assistant.
"""

import json
import logging
import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional

from openai import OpenAI

from agents.base_agent import BaseAgent, AgentState, AgentResult
from agents.memory import AgentMemory
from agents.planner import TaskPlanner, TaskStatus
from tools.tool_registry import ToolRegistry
from tools.calendar_tools import register_calendar_tools
from tools.scheduling_tools import register_scheduling_tools
from config.settings import Settings, get_settings

logger = logging.getLogger(__name__)


SYSTEM_PROMPT_TEMPLATE = """You are an intelligent voice-activated scheduling assistant with autonomous reasoning capabilities.

Current date and time: {current_time}

## Your Capabilities
You have access to the following tools:
{tool_descriptions}

## Your Behavior
1. **Think step-by-step**: Before acting, reason about what the user needs.
2. **Check conflicts**: Before scheduling, ALWAYS check for conflicts first.
3. **Be proactive**: Suggest better times if conflicts exist.
4. **Use memory**: Remember user preferences and past interactions.
5. **Confirm actions**: Always confirm what you did after executing tools.
6. **Handle ambiguity**: Ask for clarification if the request is unclear.
7. **Multi-step reasoning**: For complex requests, break them into steps and execute sequentially.

## User Preferences
{user_preferences}

## Recent Context
{recent_context}

When you need to perform calendar operations, use the available tools. Parse natural language dates/times and convert to ISO format (YYYY-MM-DDTHH:MM:SS).
Be concise, friendly, and action-oriented in your responses."""


class SchedulingAgent(BaseAgent):
    """
    Full agentic scheduling assistant with ReAct reasoning loop.

    Flow:
    1. User speaks/types → STT transcribes
    2. Agent OBSERVES the input + context
    3. Agent THINKS about what to do (LLM reasoning)
    4. Agent PLANS multi-step actions if needed
    5. Agent ACTS by calling tools (calendar, scheduling)
    6. Agent REFLECTS on results
    7. Agent RESPONDS with final answer
    8. TTS synthesizes the response
    """

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()

        super().__init__(
            name="SchedulingAgent",
            max_steps=self.settings.agent.max_reasoning_steps,
            verbose=self.settings.agent.verbose_reasoning,
        )

        # Core components
        self.memory = AgentMemory(
            persistence_path=self.settings.agent.memory_persistence_path
            if self.settings.agent.enable_memory
            else None,
            max_short_term=50,
            max_long_term=self.settings.agent.memory_max_events,
        )
        self.planner = TaskPlanner()
        self.registry = ToolRegistry()

        # LLM client
        self.llm_client: Optional[OpenAI] = None
        self.model: str = self.settings.llm.model

        # Services (initialized later)
        self.calendar_service = None
        self.stt_service = None
        self.tts_service = None

        self._initialized = False

    async def initialize(self) -> str:
        """Initialize all services and register tools."""
        errors = []

        # 1. Initialize LLM
        try:
            api_key = self.settings.llm.api_key
            if not api_key:
                raise ValueError("OPENAI_API_KEY not set")
            self.llm_client = OpenAI(api_key=api_key)
            self.model = self.settings.llm.model
            logger.info(f"LLM initialized: {self.model}")
        except Exception as e:
            errors.append(f"LLM: {e}")

        # 2. Initialize Calendar
        try:
            from services.calendar_service import CalendarService
            self.calendar_service = CalendarService()
            logger.info("Calendar service initialized")
        except Exception as e:
            errors.append(f"Calendar: {e}")
            # Create a mock calendar for demo mode
            self.calendar_service = _MockCalendarService()
            logger.warning("Using mock calendar service (demo mode)")

        # 3. Register Tools
        register_calendar_tools(self.registry, self.calendar_service)
        register_scheduling_tools(self.registry, self.calendar_service, self.memory)
        logger.info(f"Registered {len(self.registry.list_tools())} tools: {self.registry.list_tools()}")

        # 4. Initialize STT (optional)
        try:
            from services.stt_service import STTService
            self.stt_service = STTService(
                model_size=self.settings.stt.model_size,
                device=self.settings.stt.device,
                compute_type=self.settings.stt.compute_type,
            )
        except Exception as e:
            errors.append(f"STT: {e}")

        # 5. Initialize TTS (optional)
        try:
            from services.tts_service import TTSService
            self.tts_service = TTSService()
        except Exception as e:
            errors.append(f"TTS: {e}")

        self._initialized = True

        if errors:
            msg = "⚠️ Partial init. Errors:\n" + "\n".join(f"  - {e}" for e in errors)
            logger.warning(msg)
            return msg
        return "✅ All services initialized successfully!"

    # ─── Core ReAct Loop ────────────────────────────────────────────

    async def _react_loop(self, user_input: str, context: Dict) -> str:
        """
        The ReAct reasoning loop:
        Think → Act → Observe → repeat until done.
        """
        if not self._initialized:
            await self.initialize()

        # Add user message to memory
        self.memory.add_conversation("user", user_input)

        # Build system prompt with context
        system_prompt = self._build_system_prompt()

        # Build conversation messages
        messages: list = [{"role": "system", "content": system_prompt}]
        messages.extend(self.memory.get_conversation_context(last_n=20))

        # Get tools in OpenAI format
        tools: list = self.registry.get_openai_tools()

        if not self.llm_client:
            raise RuntimeError("LLM client not initialized. Call initialize() first.")

        # --- ReAct Loop ---
        for step in range(self.max_steps):
            # THINK: Call LLM
            self._set_state(AgentState.THINKING)
            self._add_thought(f"ReAct step {step + 1}: Calling LLM for reasoning...")

            llm = self.llm_client  # local ref for lambda capture
            try:
                response = await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: llm.chat.completions.create(  # type: ignore[union-attr]
                        model=self.model,
                        messages=messages,
                        tools=tools if tools else None,
                        tool_choice="auto" if tools else None,
                        max_tokens=self.settings.llm.max_tokens,
                        temperature=self.settings.llm.temperature,
                    ),
                )
            except Exception as e:
                self._add_thought(f"LLM call failed: {e}")
                raise

            message = response.choices[0].message
            finish_reason = response.choices[0].finish_reason

            # If no tool calls, we have the final response
            if not message.tool_calls:
                final_text = message.content or ""
                self._add_thought(f"LLM provided final response (no tool calls)")
                self.memory.add_conversation("assistant", final_text)
                return final_text

            # ACT: Execute tool calls
            self._set_state(AgentState.ACTING)
            self._add_thought(
                f"LLM requested {len(message.tool_calls)} tool call(s): "
                + ", ".join(tc.function.name for tc in message.tool_calls)
            )

            # Add assistant message with tool calls to conversation
            messages.append({
                "role": "assistant",
                "content": message.content,
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in message.tool_calls
                ],
            })

            # Execute each tool call
            for tool_call in message.tool_calls:
                tool_name = tool_call.function.name
                try:
                    tool_args = json.loads(tool_call.function.arguments)
                except json.JSONDecodeError:
                    tool_args = {}

                self._add_thought(
                    f"Executing tool: {tool_name}",
                    action=tool_name,
                    action_input=tool_args,
                )

                # Execute the tool
                result = await self.registry.execute(tool_name, **tool_args)

                # OBSERVE: Record the observation
                self._set_state(AgentState.REFLECTING)
                observation = result.to_json_str()
                self._add_thought(
                    f"Tool '{tool_name}' returned: {result.message}",
                    observation=observation[:500],
                )

                # Store event in memory if it was a scheduling action
                if result.success and tool_name in ("schedule_meeting", "set_reminder"):
                    self.memory.add_event_memory(
                        event_data=result.data if isinstance(result.data, dict) else {},
                        importance=0.8,
                    )

                # Add tool result to messages
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": observation,
                })

        # If we exhausted all steps
        self._add_thought("Reached maximum reasoning steps")
        return "I've completed processing your request. Let me know if you need anything else."

    # ─── Helper Methods ─────────────────────────────────────────────

    def _build_system_prompt(self) -> str:
        """Build the system prompt with current context."""
        tool_descs = "\n".join(
            f"- **{t['name']}**: {t['description']}"
            for t in self.registry.list_tools_with_descriptions()
        )

        prefs = "\n".join(
            f"- {k}: {v}" for k, v in self.memory.user_preferences.items()
        )

        # Get recent relevant memories
        recent_memories = self.memory.get_recent_events(days=3)
        recent_ctx = ""
        if recent_memories:
            recent_ctx = "Recent events:\n" + "\n".join(
                f"- {m.get('title', 'Event')} at {m.get('start', 'unknown time')}"
                for m in recent_memories[:5]
            )

        return SYSTEM_PROMPT_TEMPLATE.format(
            current_time=datetime.now().strftime("%A, %B %d, %Y at %I:%M %p"),
            tool_descriptions=tool_descs,
            user_preferences=prefs or "No preferences set yet.",
            recent_context=recent_ctx or "No recent context.",
        )

    async def process_voice(self, audio_input) -> Dict[str, Any]:
        """
        Full voice pipeline: Audio → STT → Agent → TTS → Audio.

        Returns dict with: transcription, response, audio_path, reasoning_chain
        """
        import numpy as np
        import wave
        import os

        if not self._initialized:
            await self.initialize()

        result = {
            "transcription": "",
            "response": "",
            "audio_path": "",
            "reasoning_chain": [],
        }

        # Step 1: Transcribe
        if audio_input is None:
            result["response"] = "⚠️ Please record audio first."
            return result

        if self.stt_service is None:
            result["response"] = "⚠️ Speech-to-text service not available."
            return result

        try:
            if isinstance(audio_input, tuple):
                sample_rate, audio_data = audio_input
                # Save to temp file
                output_dir = self.settings.output_dir
                os.makedirs(output_dir, exist_ok=True)
                audio_path = os.path.join(
                    output_dir,
                    f"recording_{datetime.now().strftime('%Y%m%d_%H%M%S')}.wav",
                )
                audio_int16 = (np.array(audio_data) * 32767).astype(np.int16)
                with wave.open(audio_path, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(sample_rate)
                    wf.writeframes(audio_int16.tobytes())
            else:
                audio_path = audio_input

            loop = asyncio.get_event_loop()
            transcription_result = await loop.run_in_executor(
                None, self.stt_service.transcribe, audio_path
            )
            result["transcription"] = transcription_result.get("text", "")
        except Exception as e:
            result["response"] = f"❌ Transcription failed: {e}"
            return result

        if not result["transcription"]:
            result["response"] = "❌ Could not transcribe audio."
            return result

        # Step 2: Run the agent
        agent_result = await self.run(result["transcription"])
        result["response"] = agent_result.response
        result["reasoning_chain"] = [s.to_dict() for s in agent_result.reasoning_chain]

        # Step 3: TTS
        if self.tts_service and agent_result.response:
            try:
                output_dir = self.settings.output_dir
                tts_path = os.path.join(
                    output_dir,
                    f"response_{datetime.now().strftime('%Y%m%d_%H%M%S')}.wav",
                )
                await loop.run_in_executor(
                    None, self.tts_service.synthesize, agent_result.response, tts_path
                )
                result["audio_path"] = tts_path
            except Exception as e:
                logger.error(f"TTS failed: {e}")

        return result

    async def process_text(self, text_input: str) -> Dict[str, Any]:
        """
        Text-only pipeline: Text → Agent → Response.

        Returns dict with: response, reasoning_chain
        """
        if not self._initialized:
            await self.initialize()

        if not text_input.strip():
            return {"response": "Please enter a message.", "reasoning_chain": []}

        agent_result = await self.run(text_input)
        return {
            "response": agent_result.response,
            "reasoning_chain": [s.to_dict() for s in agent_result.reasoning_chain],
            "success": agent_result.success,
            "steps": agent_result.total_steps,
            "execution_time_ms": agent_result.execution_time_ms,
        }

    def get_reasoning_display(self, reasoning_chain: List[Dict]) -> str:
        """Format reasoning chain for display in the UI."""
        if not reasoning_chain:
            return ""

        lines = ["### 🧠 Agent Reasoning Chain\n"]
        for step in reasoning_chain:
            state_emoji = {
                "observing": "👁️",
                "thinking": "🤔",
                "planning": "📋",
                "acting": "⚡",
                "reflecting": "🔍",
                "responding": "💬",
                "error": "❌",
                "completed": "✅",
            }.get(step.get("state", ""), "•")

            lines.append(f"**{state_emoji} Step {step['step']}** ({step['state']})")
            lines.append(f"  {step['thought']}")

            if step.get("action"):
                lines.append(f"  → Tool: `{step['action']}`")
            if step.get("observation"):
                obs = step["observation"][:200]
                lines.append(f"  ← Result: {obs}")
            lines.append("")

        return "\n".join(lines)

    def reset(self):
        """Reset agent state for a new conversation."""
        self.memory.clear_working()
        self.reasoning_chain = []
        self.current_step = 0


class _MockCalendarService:
    """Mock calendar service for demo mode when Google Calendar is unavailable."""

    def __init__(self):
        self._events: List[Dict] = [
            {
                "id": "mock_1",
                "title": "Team Standup",
                "start": datetime.now().replace(hour=9, minute=0).isoformat(),
                "end": datetime.now().replace(hour=9, minute=30).isoformat(),
                "location": "Zoom",
                "description": "Daily team standup",
            },
            {
                "id": "mock_2",
                "title": "Lunch Break",
                "start": datetime.now().replace(hour=12, minute=0).isoformat(),
                "end": datetime.now().replace(hour=13, minute=0).isoformat(),
                "location": "",
                "description": "",
            },
        ]
        self._next_id = 3

    def schedule_meeting(self, title, start_datetime, end_datetime, description=None, attendees=None, location=None):
        event = {
            "id": f"mock_{self._next_id}",
            "title": title,
            "start": start_datetime,
            "end": end_datetime,
            "location": location or "",
            "description": description or "",
            "link": f"https://calendar.google.com/event/mock_{self._next_id}",
            "status": "success",
        }
        self._next_id += 1
        self._events.append(event)
        return event

    def set_reminder(self, title, reminder_datetime, description=None):
        from datetime import timedelta
        end = datetime.fromisoformat(reminder_datetime.replace("Z", "+00:00")) + timedelta(minutes=15)
        return self.schedule_meeting(
            title=f"⏰ Reminder: {title}",
            start_datetime=reminder_datetime,
            end_datetime=end.isoformat(),
            description=description,
        )

    def list_events(self, start_date=None, end_date=None, max_results=10):
        return self._events[:max_results]

    def cancel_event(self, event_id=None, event_title=None):
        for i, e in enumerate(self._events):
            if (event_id and e["id"] == event_id) or (event_title and event_title.lower() in e["title"].lower()):
                self._events.pop(i)
                return {"status": "success", "message": "Event cancelled", "event_id": e["id"]}
        return {"status": "error", "message": "Event not found"}
