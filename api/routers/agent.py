"""
Agent Router — Health, status, and memory introspection endpoints.
"""

import logging
from datetime import datetime

from fastapi import APIRouter, Depends

from api.schemas.agent import (
    AgentMemoryResponse,
    AgentStatusResponse,
    HealthResponse,
    MemoryInfo,
)
from api.dependencies import get_agent

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["agent"])


@router.get("/health", response_model=HealthResponse)
async def health(agent=Depends(get_agent)):
    """Service health check with agent initialization status."""
    return HealthResponse(
        status="healthy",
        initialized=agent._initialized,
        tools=agent.registry.list_tools() if agent._initialized else [],
        timestamp=datetime.now().isoformat(),
    )


@router.get("/agent/status", response_model=AgentStatusResponse)
async def agent_status(agent=Depends(get_agent)):
    """Get current agent state, tools, and memory summary."""
    if not agent._initialized:
        return AgentStatusResponse(initialized=False)

    return AgentStatusResponse(
        initialized=True,
        state=agent.state.value if hasattr(agent, "state") else "idle",
        tools=agent.registry.list_tools_with_descriptions(),
        memory=MemoryInfo(
            conversation_count=len(agent.memory.short_term),
            long_term_count=len(agent.memory.long_term),
            preferences=dict(agent.memory.user_preferences),
        ),
        model=agent.model,
    )


@router.get("/agent/memory", response_model=AgentMemoryResponse)
async def agent_memory(agent=Depends(get_agent)):
    """Get detailed agent memory contents."""
    if not agent._initialized:
        return AgentMemoryResponse(error="Agent not initialized")

    return AgentMemoryResponse(
        short_term=list(agent.memory.short_term)[-10:],
        long_term_count=len(agent.memory.long_term),
        preferences=dict(agent.memory.user_preferences),
        working=dict(agent.memory.working),
    )
