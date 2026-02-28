"""
Tool Registry - Central registry for all agent tools.
Supports auto-discovery, validation, and schema generation.
"""

import logging
from typing import Any, Dict, List, Optional

from tools.base_tool import BaseTool, ToolResult

logger = logging.getLogger(__name__)


class ToolRegistry:
    """
    Central registry for all agent tools.
    Tools register themselves here and the agent/LLM can discover them.
    """

    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}

    def register(self, tool: BaseTool):
        """Register a tool instance."""
        if tool.name in self._tools:
            logger.warning(f"Tool '{tool.name}' already registered, overwriting")
        self._tools[tool.name] = tool
        logger.info(f"Registered tool: {tool.name}")

    def unregister(self, name: str):
        """Remove a tool from the registry."""
        self._tools.pop(name, None)

    def get(self, name: str) -> Optional[BaseTool]:
        """Get a tool by name."""
        return self._tools.get(name)

    def list_tools(self) -> List[str]:
        """List all registered tool names."""
        return list(self._tools.keys())

    def list_tools_with_descriptions(self) -> List[Dict[str, str]]:
        """List tools with their descriptions."""
        return [
            {"name": t.name, "description": t.description}
            for t in self._tools.values()
        ]

    async def execute(self, tool_name: str, **kwargs) -> ToolResult:
        """Execute a tool by name with given arguments."""
        tool = self._tools.get(tool_name)
        if not tool:
            return ToolResult(
                success=False,
                error=f"Unknown tool: {tool_name}",
                message=f"Tool '{tool_name}' not found. Available: {self.list_tools()}",
            )

        try:
            logger.info(f"Executing tool: {tool_name} with args: {kwargs}")
            result = await tool.execute(**kwargs)
            logger.info(f"Tool {tool_name} result: success={result.success}")
            return result
        except Exception as e:
            logger.error(f"Tool {tool_name} failed: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=str(e),
                message=f"Tool '{tool_name}' execution failed: {str(e)}",
            )

    def get_openai_tools(self) -> List[Dict]:
        """Get all tools in OpenAI function calling format."""
        return [t.to_openai_schema() for t in self._tools.values()]

    def get_anthropic_tools(self) -> List[Dict]:
        """Get all tools in Anthropic tool calling format."""
        return [t.to_anthropic_schema() for t in self._tools.values()]

    def get_mcp_tools(self) -> List[Dict]:
        """Get all tools in MCP format."""
        return [t.to_mcp_schema() for t in self._tools.values()]
