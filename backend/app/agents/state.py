"""LangGraph 状态定义。"""
from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    session_id: str
    user_input: str
    user_id: str | None

    # Supervisor 输出
    intent: str
    domains: list[str]          # 待执行的领域队列
    active_domain: str | None   # 当前节点
    order_id: str | None
    sku_id: str | None

    # 执行产物
    context: dict[str, Any]
    tool_calls: list[dict[str, Any]]
    answers: dict[str, str]
    answer: str

    # 控制标记
    escalated: bool
    need_approval: bool
    error: str | None

    # 执行追踪：向后兼容的原始日志 + 面向展示的结构化步骤
    trace: list[str]
    steps: list[dict[str, Any]]
