"""
LLM Service using OpenAI API
Handles natural language understanding and tool calling for scheduling tasks.
"""

import os
import json
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from openai import OpenAI

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LLMService:
    """LLM service using OpenAI API with function calling."""
    
    # Tool definitions for OpenAI
    TOOLS = [
        {
            "type": "function",
            "function": {
                "name": "schedule_meeting",
                "description": "Schedule a meeting or event in the user's calendar. Use this when the user wants to create a new meeting, appointment, or event.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "title": {
                            "type": "string",
                            "description": "Title or summary of the meeting"
                        },
                        "start_datetime": {
                            "type": "string",
                            "description": "Start date and time in ISO format (YYYY-MM-DDTHH:MM:SS)"
                        },
                        "end_datetime": {
                            "type": "string",
                            "description": "End date and time in ISO format (YYYY-MM-DDTHH:MM:SS)"
                        },
                        "description": {
                            "type": "string",
                            "description": "Optional detailed description of the meeting"
                        },
                        "attendees": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Optional list of attendee email addresses"
                        },
                        "location": {
                            "type": "string",
                            "description": "Optional meeting location or video conference link"
                        }
                    },
                    "required": ["title", "start_datetime", "end_datetime"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "set_reminder",
                "description": "Set a reminder for a specific date and time. Use this when the user wants to be reminded about something.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "title": {
                            "type": "string",
                            "description": "What to be reminded about"
                        },
                        "reminder_datetime": {
                            "type": "string",
                            "description": "When to send the reminder in ISO format (YYYY-MM-DDTHH:MM:SS)"
                        },
                        "description": {
                            "type": "string",
                            "description": "Optional additional details about the reminder"
                        }
                    },
                    "required": ["title", "reminder_datetime"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "list_events",
                "description": "List upcoming events from the calendar. Use this when the user asks about their schedule or what meetings they have.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "start_date": {
                            "type": "string",
                            "description": "Start date to list events from (YYYY-MM-DD). Defaults to today."
                        },
                        "end_date": {
                            "type": "string",
                            "description": "End date to list events until (YYYY-MM-DD). Defaults to 7 days from start."
                        },
                        "max_results": {
                            "type": "integer",
                            "description": "Maximum number of events to return. Defaults to 10."
                        }
                    }
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "cancel_event",
                "description": "Cancel or delete an event from the calendar. Use this when the user wants to cancel a meeting or remove an event.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "event_id": {
                            "type": "string",
                            "description": "The ID of the event to cancel"
                        },
                        "event_title": {
                            "type": "string",
                            "description": "The title of the event to help identify it"
                        }
                    }
                }
            }
        }
    ]
    
    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-4-turbo"):
        """
        Initialize OpenAI API client.
        
        Args:
            api_key: OpenAI API key (or set OPENAI_API_KEY env var)
            model: OpenAI model to use (gpt-4-turbo, gpt-4, gpt-3.5-turbo, etc.)
        """
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY must be set in environment or passed as argument")
        
        self.model = model
        self.client = OpenAI(api_key=self.api_key)
        
        self.conversation_history: List[Dict[str, Any]] = []
        
        logger.info(f"LLM Service initialized with model: {self.model}")
    
    def process_message(
        self,
        user_message: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 4096
    ) -> Dict[str, Any]:
        """
        Process user message and return response with potential tool calls.
        
        Args:
            user_message: User's input message
            system_prompt: Optional system prompt to guide behavior
            max_tokens: Maximum tokens in response
            
        Returns:
            Dictionary with response text and tool calls
        """
        logger.info(f"Processing message: '{user_message[:100]}...'")
        
        # Add user message to history
        self.conversation_history.append({
            "role": "user",
            "content": user_message
        })
        
        # Default system prompt
        if system_prompt is None:
            system_prompt = f"""You are a helpful voice AI assistant that manages calendars and schedules. 
Current date and time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

Your capabilities:
1. Schedule meetings and appointments
2. Set reminders
3. List upcoming events
4. Cancel events

When users make requests:
- Parse natural language dates/times (e.g., "tomorrow at 3pm", "next Monday")
- Convert to ISO format for function calls
- Ask for clarification if information is missing
- Be concise and friendly in responses
- Confirm actions after completing them

Always use the provided functions to interact with the calendar. Do not make up event IDs or data."""
        
        # Build messages with system prompt
        messages = [{"role": "system", "content": system_prompt}] + self.conversation_history
        
        try:
            # Call OpenAI with tools
            response = self.client.chat.completions.create(
                model=self.model,
                max_tokens=max_tokens,
                messages=messages,
                tools=self.TOOLS,
                tool_choice="auto"
            )
            
            message = response.choices[0].message
            
            # Process response
            result = {
                "text": message.content or "",
                "tool_calls": [],
                "stop_reason": response.choices[0].finish_reason
            }
            
            # Extract tool calls
            if message.tool_calls:
                for tool_call in message.tool_calls:
                    result["tool_calls"].append({
                        "id": tool_call.id,
                        "name": tool_call.function.name,
                        "input": json.loads(tool_call.function.arguments)
                    })
            
            # Add assistant response to history
            self.conversation_history.append({
                "role": "assistant",
                "content": message.content,
                "tool_calls": message.tool_calls
            })
            
            logger.info(f"LLM response: {result['text'][:100] if result['text'] else 'Tool calls only'}")
            logger.info(f"Tool calls: {len(result['tool_calls'])}")
            
            return result
            
        except Exception as e:
            logger.error(f"LLM processing failed: {e}")
            raise
    
    def submit_tool_results(
        self,
        tool_results: List[Dict[str, Any]],
        max_tokens: int = 4096
    ) -> Dict[str, Any]:
        """
        Submit tool execution results back to OpenAI for final response.
        
        Args:
            tool_results: List of tool results with format:
                [{"tool_call_id": "...", "content": "..."}]
            max_tokens: Maximum tokens in response
            
        Returns:
            Dictionary with final response
        """
        logger.info(f"Submitting {len(tool_results)} tool results")
        
        # Convert tool results to OpenAI format
        tool_messages = []
        for result in tool_results:
            tool_messages.append({
                "role": "tool",
                "tool_call_id": result.get("tool_use_id") or result.get("tool_call_id"),
                "content": result.get("content", "")
            })
        
        # Add tool results to conversation
        self.conversation_history.extend(tool_messages)
        
        try:
            # Get final response from OpenAI
            response = self.client.chat.completions.create(
                model=self.model,
                max_tokens=max_tokens,
                messages=[{"role": "system", "content": f"Current time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"}] + self.conversation_history,
                tools=self.TOOLS,
                tool_choice="auto"
            )
            
            message = response.choices[0].message
            
            # Process response
            result = {
                "text": message.content or "",
                "tool_calls": [],
                "stop_reason": response.choices[0].finish_reason
            }
            
            # Check for additional tool calls
            if message.tool_calls:
                for tool_call in message.tool_calls:
                    result["tool_calls"].append({
                        "id": tool_call.id,
                        "name": tool_call.function.name,
                        "input": json.loads(tool_call.function.arguments)
                    })
            
            # Add to history
            self.conversation_history.append({
                "role": "assistant",
                "content": message.content,
                "tool_calls": message.tool_calls
            })
            
            logger.info(f"Final response: {result['text'][:100]}")
            
            return result
            
        except Exception as e:
            logger.error(f"Tool result submission failed: {e}")
            raise
    
    def reset_conversation(self):
        """Clear conversation history."""
        self.conversation_history = []
        logger.info("Conversation history reset")
    
    def get_conversation_history(self) -> List[Dict[str, Any]]:
        """Get current conversation history."""
        return self.conversation_history.copy()


# Global instance for reuse
_llm_instance: Optional[LLMService] = None


def get_llm_service(
    api_key: Optional[str] = None,
    model: str = "gpt-4-turbo"
) -> LLMService:
    """
    Get or create LLM service instance (singleton pattern).
    
    Args:
        api_key: OpenAI API key
        model: OpenAI model name
        
    Returns:
        LLMService instance
    """
    global _llm_instance
    
    if _llm_instance is None:
        _llm_instance = LLMService(api_key=api_key, model=model)
    
    return _llm_instance


if __name__ == "__main__":
    # Test the service
    try:
        llm = get_llm_service()
        print("LLM Service initialized successfully!")
        print(f"Model: {llm.model}")
        print(f"Tools available: {len(llm.TOOLS)}")
        for tool in llm.TOOLS:
            print(f"  - {tool['function']['name']}: {tool['function']['description']}")
    except ValueError as e:
        print(f"Error: {e}")
        print("Please set OPENAI_API_KEY environment variable")
