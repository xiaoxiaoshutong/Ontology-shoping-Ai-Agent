"""对话接口请求/响应模型。"""
from typing import Any

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="用户输入")
    session_id: str | None = Field(None, description="会话 ID，为空则新建")
    user_id: str | None = Field(None, description="用户 ID")


class ToolCallRecord(BaseModel):
    tool: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    result: Any = None
    status: str = "success"  # success | failed | skipped


class ExecutionStep(BaseModel):
    """一个可展示的执行步骤：节点、动作、判定依据、执行结果。"""

    node: str
    action: str
    detail: str
    result: str


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    intent: str | None = None
    domain: str | None = None
    escalated: bool = False
    need_approval: bool = False
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    steps: list[ExecutionStep] = Field(default_factory=list)
    trace: list[str] = Field(default_factory=list)


class TaskStatusEvent(BaseModel):
    """WebSocket 推送的任务状态事件。"""

    task_id: str
    session_id: str
    status: str  # created | running | waiting_approval | finished | failed | escalated
    message: str
    node: str | None = None
