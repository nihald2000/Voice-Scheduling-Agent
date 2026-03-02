"""
Dependency Injection for FastAPI.
Centralizes agent, settings, and service singletons so routers
get them via Depends() — the standard FastAPI scalability pattern.
"""

import logging
from typing import AsyncGenerator

from config.settings import Settings, get_settings

logger = logging.getLogger(__name__)

# ─── Singleton holders ───────────────────────────────────────────

_agent_instance = None
_settings_instance = None


def get_app_settings() -> Settings:
    """Provide the global Settings singleton."""
    global _settings_instance
    if _settings_instance is None:
        _settings_instance = get_settings()
    return _settings_instance


async def get_agent():
    """
    Provide the global SchedulingAgent singleton.
    Lazily initializes on first request.
    """
    global _agent_instance
    if _agent_instance is None:
        from agents.scheduling_agent import SchedulingAgent
        settings = get_app_settings()
        _agent_instance = SchedulingAgent(settings=settings)
    if not _agent_instance._initialized:
        await _agent_instance.initialize()
    return _agent_instance


async def get_calendar_service():
    """Provide the calendar service from the agent."""
    agent = await get_agent()
    return agent.calendar_service


def reset_agent():
    """Reset the agent singleton (useful for testing)."""
    global _agent_instance
    _agent_instance = None
