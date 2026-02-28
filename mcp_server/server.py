"""
MCP (Model Context Protocol) Server.
Exposes the scheduling agent's tools as MCP-compatible endpoints,
allowing external AI tools (like VS Code Copilot, Claude Desktop, etc.)
to use this agent's calendar capabilities.

Implements the MCP specification:
- tools/list  → Discover available tools
- tools/call  → Execute a tool
- resources/list → List available resources
- resources/read → Read a resource
"""

import json
import logging
import asyncio
import sys
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class MCPServer:
    """
    Model Context Protocol server that wraps the scheduling agent's tools.
    Supports JSON-RPC 2.0 over stdio (standard MCP transport).
    """

    def __init__(self, tool_registry, agent_memory=None, config=None):
        """
        Args:
            tool_registry: ToolRegistry instance with registered tools
            agent_memory: Optional AgentMemory for resource access
            config: Optional MCPConfig
        """
        self.registry = tool_registry
        self.memory = agent_memory
        self.config = config or {}
        self.server_info = {
            "name": getattr(config, "server_name", "voice-scheduling-agent"),
            "version": getattr(config, "server_version", "1.0.0"),
        }

        # MCP method handlers
        self._handlers = {
            "initialize": self._handle_initialize,
            "tools/list": self._handle_tools_list,
            "tools/call": self._handle_tools_call,
            "resources/list": self._handle_resources_list,
            "resources/read": self._handle_resources_read,
            "prompts/list": self._handle_prompts_list,
            "prompts/get": self._handle_prompts_get,
            "ping": self._handle_ping,
        }

    async def handle_request(self, request: Dict) -> Dict:
        """
        Handle an incoming MCP JSON-RPC 2.0 request.

        Args:
            request: JSON-RPC 2.0 request object

        Returns:
            JSON-RPC 2.0 response object
        """
        request_id = request.get("id")
        method = request.get("method", "")
        params = request.get("params", {})

        logger.info(f"MCP request: {method}")

        handler = self._handlers.get(method)
        if not handler:
            return self._error_response(request_id, -32601, f"Method not found: {method}")

        try:
            result = await handler(params)
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": result,
            }
        except Exception as e:
            logger.error(f"MCP handler error: {e}", exc_info=True)
            return self._error_response(request_id, -32603, str(e))

    # ─── Handler Methods ────────────────────────────────────────────

    async def _handle_initialize(self, params: Dict) -> Dict:
        """Handle the initialize handshake."""
        return {
            "protocolVersion": "2024-11-05",
            "capabilities": {
                "tools": {},
                "resources": {},
                "prompts": {},
            },
            "serverInfo": self.server_info,
        }

    async def _handle_tools_list(self, params: Dict) -> Dict:
        """Return all available tools in MCP format."""
        tools = self.registry.get_mcp_tools()
        return {"tools": tools}

    async def _handle_tools_call(self, params: Dict) -> Dict:
        """Execute a tool and return the result."""
        tool_name = params.get("name", "")
        arguments = params.get("arguments", {})

        result = await self.registry.execute(tool_name, **arguments)

        return {
            "content": [
                {
                    "type": "text",
                    "text": result.to_json_str(),
                }
            ],
            "isError": not result.success,
        }

    async def _handle_resources_list(self, params: Dict) -> Dict:
        """List available resources (calendar data, memory, etc.)."""
        resources = [
            {
                "uri": "scheduling://calendar/events",
                "name": "Calendar Events",
                "description": "Current upcoming calendar events",
                "mimeType": "application/json",
            },
            {
                "uri": "scheduling://memory/summary",
                "name": "Agent Memory Summary",
                "description": "Summary of the agent's memory state",
                "mimeType": "application/json",
            },
            {
                "uri": "scheduling://preferences",
                "name": "User Preferences",
                "description": "User's scheduling preferences",
                "mimeType": "application/json",
            },
        ]
        return {"resources": resources}

    async def _handle_resources_read(self, params: Dict) -> Dict:
        """Read a specific resource."""
        uri = params.get("uri", "")

        if uri == "scheduling://calendar/events":
            # Get events using the list_events tool
            result = await self.registry.execute("list_events")
            content = result.to_json_str()
        elif uri == "scheduling://memory/summary":
            if self.memory:
                content = json.dumps(self.memory.get_summary(), default=str)
            else:
                content = json.dumps({"message": "Memory not available"})
        elif uri == "scheduling://preferences":
            if self.memory:
                content = json.dumps(self.memory.user_preferences, default=str)
            else:
                content = json.dumps({"message": "Memory not available"})
        else:
            return self._error_response(None, -32602, f"Unknown resource: {uri}")

        return {
            "contents": [
                {
                    "uri": uri,
                    "mimeType": "application/json",
                    "text": content,
                }
            ]
        }

    async def _handle_prompts_list(self, params: Dict) -> Dict:
        """List available prompt templates."""
        return {
            "prompts": [
                {
                    "name": "schedule_meeting",
                    "description": "Schedule a new meeting with smart suggestions",
                    "arguments": [
                        {"name": "topic", "description": "Meeting topic", "required": True},
                        {"name": "duration", "description": "Duration in minutes", "required": False},
                    ],
                },
                {
                    "name": "daily_briefing",
                    "description": "Get a summary of today's schedule",
                },
                {
                    "name": "find_time",
                    "description": "Find available time slots",
                    "arguments": [
                        {"name": "duration", "description": "Required duration in minutes", "required": False},
                    ],
                },
            ]
        }

    async def _handle_prompts_get(self, params: Dict) -> Dict:
        """Get a specific prompt template."""
        prompt_name = params.get("name", "")
        arguments = params.get("arguments", {})

        prompts = {
            "schedule_meeting": {
                "messages": [
                    {
                        "role": "user",
                        "content": {
                            "type": "text",
                            "text": f"Schedule a {arguments.get('duration', 60)}-minute meeting about: {arguments.get('topic', 'general meeting')}. "
                                    f"First check for conflicts, then find the best available time, and create the event.",
                        },
                    }
                ]
            },
            "daily_briefing": {
                "messages": [
                    {
                        "role": "user",
                        "content": {
                            "type": "text",
                            "text": "Give me a briefing of my schedule for today. List all my events and highlight any conflicts or gaps.",
                        },
                    }
                ]
            },
            "find_time": {
                "messages": [
                    {
                        "role": "user",
                        "content": {
                            "type": "text",
                            "text": f"Find available time slots of at least {arguments.get('duration', 60)} minutes in the next 5 business days.",
                        },
                    }
                ]
            },
        }

        prompt = prompts.get(prompt_name)
        if not prompt:
            return self._error_response(None, -32602, f"Unknown prompt: {prompt_name}")
        return prompt

    async def _handle_ping(self, params: Dict) -> Dict:
        return {}

    # ─── Transport: stdio ───────────────────────────────────────────

    async def run_stdio(self):
        """
        Run the MCP server using stdio transport (JSON-RPC over stdin/stdout).
        This is the standard MCP transport used by Claude Desktop, VS Code, etc.
        """
        logger.info(f"MCP Server starting (stdio): {self.server_info['name']} v{self.server_info['version']}")

        reader = asyncio.StreamReader()
        protocol = asyncio.StreamReaderProtocol(reader)
        await asyncio.get_event_loop().connect_read_pipe(lambda: protocol, sys.stdin)

        writer_transport, writer_protocol = await asyncio.get_event_loop().connect_write_pipe(
            asyncio.streams.FlowControlMixin, sys.stdout
        )
        writer = asyncio.StreamWriter(writer_transport, writer_protocol, reader, asyncio.get_event_loop())

        while True:
            try:
                line = await reader.readline()
                if not line:
                    break

                request = json.loads(line.decode().strip())
                response = await self.handle_request(request)

                response_bytes = (json.dumps(response) + "\n").encode()
                writer.write(response_bytes)
                await writer.drain()

            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON: {e}")
            except Exception as e:
                logger.error(f"Error in stdio loop: {e}", exc_info=True)
                break

    # ─── Helpers ────────────────────────────────────────────────────

    @staticmethod
    def _error_response(request_id, code: int, message: str) -> Dict:
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": code, "message": message},
        }
