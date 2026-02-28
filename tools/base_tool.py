"""
Base Tool class for the agentic framework.
All tools inherit from this and register themselves.
"""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


@dataclass
class ToolResult:
    """Standard result from tool execution."""
    success: bool
    data: Any = None
    error: Optional[str] = None
    message: str = ""

    def to_dict(self) -> Dict:
        result = {
            "success": self.success,
            "message": self.message,
        }
        if self.data is not None:
            result["data"] = self.data
        if self.error:
            result["error"] = self.error
        return result

    def to_json_str(self) -> str:
        import json
        return json.dumps(self.to_dict(), default=str)


class BaseTool(ABC):
    """
    Abstract base class for all agent tools.

    Each tool must define:
    - name: Unique identifier
    - description: What it does (shown to LLM)
    - parameters_schema: JSON Schema for input params
    - execute(): The actual logic
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique tool name."""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """Human-readable description for LLM."""
        ...

    @property
    @abstractmethod
    def parameters_schema(self) -> Dict:
        """JSON Schema for the tool's parameters."""
        ...

    @abstractmethod
    async def execute(self, **kwargs) -> ToolResult:
        """Execute the tool with given parameters."""
        ...

    def to_openai_schema(self) -> Dict:
        """Convert to OpenAI function calling format."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters_schema,
            },
        }

    def to_anthropic_schema(self) -> Dict:
        """Convert to Anthropic tool calling format."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.parameters_schema,
        }

    def to_mcp_schema(self) -> Dict:
        """Convert to MCP tool format."""
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.parameters_schema,
        }
