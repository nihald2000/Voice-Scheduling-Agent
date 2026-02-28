"""
MCP Server Runner - Standalone entry point for the MCP server.
Run this to expose the scheduling agent's tools via MCP protocol.

Usage:
    python run_mcp.py

Add to your MCP client config (e.g., Claude Desktop, VS Code):
{
    "mcpServers": {
        "voice-scheduling-agent": {
            "command": "python",
            "args": ["run_mcp.py"],
            "cwd": "/path/to/Voice-Scheduling-Agent"
        }
    }
}
"""

import asyncio
import logging
import sys

logging.basicConfig(level=logging.INFO, stream=sys.stderr)
logger = logging.getLogger(__name__)


async def main():
    """Initialize the agent and start the MCP server."""
    from agents.scheduling_agent import SchedulingAgent
    from mcp_server.server import MCPServer
    from config.settings import get_settings

    settings = get_settings()

    # Initialize the scheduling agent
    logger.info("Initializing Scheduling Agent for MCP server...")
    agent = SchedulingAgent(settings=settings)
    init_result = await agent.initialize()
    logger.info(f"Agent initialization: {init_result}")

    # Create and run MCP server
    mcp_server = MCPServer(
        tool_registry=agent.registry,
        agent_memory=agent.memory,
        config=settings.mcp,
    )

    logger.info(f"Starting MCP server: {settings.mcp.server_name} v{settings.mcp.server_version}")
    logger.info(f"Available tools: {agent.registry.list_tools()}")

    await mcp_server.run_stdio()


if __name__ == "__main__":
    asyncio.run(main())
