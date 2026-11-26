"""LangGraph 编排图：Supervisor → 专业 Agent（可多领域串行）→ Finalize。

跨领域任务通过 domains 队列在多个 Agent 节点间流转，体现 Supervisor 拆解能力。
"""
from langgraph.graph import END, StateGraph

from app.agents.aftersales_agent import aftersales_agent_node
from app.agents.common import append_trace, record_step
from app.agents.order_agent import order_agent_node
from app.agents.product_agent import product_agent_node
from app.agents.state import AgentState
from app.agents.supervisor import supervisor_node

NODE_BY_DOMAIN = {
    "product": "product_agent",
    "order": "order_agent",
    "aftersales": "aftersales_agent",
}


def route_next(state: AgentState) -> str:
    active = state.get("active_domain")
    return NODE_BY_DOMAIN.get(active, "finalize")


def finalize_node(state: AgentState) -> dict:
    answers = state.get("answers") or {}
    parts = [answers[k] for k in ("product", "order", "aftersales") if k in answers]
    answer = "\n".join(parts) or "抱歉，我暂时无法理解这个问题，可以换个说法或转人工客服。"
    if state.get("escalated"):
        answer += "\n（已转人工处理）"
    if state.get("need_approval"):
        answer += "\n（该操作需人工审批后执行）"
    steps = record_step(
        state,
        "finalize",
        "汇总答案",
        f"已收集 {len(answers)} 个领域结果",
        f"输出最终回复（{len(answer)} 字）",
    )
    return {
        "answer": answer,
        "steps": steps,
        "trace": append_trace(state, "finalize", "答案已汇总"),
    }


def build_graph():
    builder = StateGraph(AgentState)
    builder.add_node("supervisor", supervisor_node)
    builder.add_node("product_agent", product_agent_node)
    builder.add_node("order_agent", order_agent_node)
    builder.add_node("aftersales_agent", aftersales_agent_node)
    builder.add_node("finalize", finalize_node)

    builder.set_entry_point("supervisor")
    builder.add_conditional_edges("supervisor", route_next)
    for node in NODE_BY_DOMAIN.values():
        builder.add_conditional_edges(node, route_next)
    builder.add_edge("finalize", END)
    return builder.compile()


graph = build_graph()


def run_agent(
    user_input: str, session_id: str | None = None, user_id: str | None = None
) -> dict:
    import uuid

    from app.config import get_settings
    from app.harness.mock_data import reset_mock_state

    # Mock 演示：每次请求前重置状态，保证场景可重复（真实系统无此步骤）
    if get_settings().use_mock_data:
        reset_mock_state()

    return graph.invoke(
        {
            "session_id": session_id or str(uuid.uuid4()),
            "user_input": user_input,
            "user_id": user_id,
            "domains": [],
            "tool_calls": [],
            "answers": {},
            "steps": [],
            "trace": [],
        }
    )
