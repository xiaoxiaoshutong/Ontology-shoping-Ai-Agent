"""HTTP 对话接口。"""
import uuid

from fastapi import APIRouter

from app.agents.graph import run_agent
from app.schemas.chat import ChatRequest, ChatResponse, ExecutionStep, ToolCallRecord

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    session_id = request.session_id or str(uuid.uuid4())
    result = run_agent(request.message, session_id, request.user_id)
    return ChatResponse(
        session_id=session_id,
        answer=result.get("answer", ""),
        intent=result.get("intent"),
        domain=result.get("active_domain"),
        escalated=bool(result.get("escalated")),
        need_approval=bool(result.get("need_approval")),
        tool_calls=[ToolCallRecord(**c) for c in result.get("tool_calls", [])],
        steps=[ExecutionStep(**s) for s in result.get("steps", [])],
        trace=result.get("trace", []),
    )
