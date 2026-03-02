"""
Chat Router — Handles text-based conversation with the scheduling agent.
"""

import logging
from fastapi import APIRouter, Depends, HTTPException

from api.schemas.chat import ChatRequest, ChatResponse
from api.dependencies import get_agent

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest, agent=Depends(get_agent)):
    """
    Send a text message to the scheduling agent.

    The agent uses ReAct reasoning to process the message,
    optionally calling calendar tools before responding.
    """
    try:
        result = await agent.process_text(payload.message)
        return ChatResponse(
            response=result.get("response", ""),
            reasoning_chain=result.get("reasoning_chain", []),
            success=result.get("success", True),
            steps=result.get("steps", 0),
            execution_time_ms=result.get("execution_time_ms", 0),
            session_id=payload.session_id,
        )
    except Exception as e:
        logger.error(f"Chat error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Agent processing error: {str(e)}")
