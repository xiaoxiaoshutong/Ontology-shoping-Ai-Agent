"""Agent 节点共享工具：领域队列推进与链路追踪。"""
from typing import Any

from app.agents.state import AgentState


def advance(state: AgentState) -> tuple[str | None, list[str]]:
    """从待执行领域队列取出下一个节点。"""
    domains = list(state.get("domains") or [])
    active = domains.pop(0) if domains else None
    return active, domains


def append_trace(state: AgentState, node: str, detail: str) -> list[str]:
    trace = list(state.get("trace") or [])
    trace.append(f"{node}: {detail}")
    return trace


def record_step(
    state: AgentState,
    node: str,
    action: str,
    detail: str,
    result: str,
) -> list[dict[str, Any]]:
    """记录一个结构化执行步骤，供前端展示真实的判定依据与产物。"""
    steps = list(state.get("steps") or [])
    steps.append(
        {
            "node": node,
            "action": action,
            "detail": detail,
            "result": result,
        }
    )
    return steps
