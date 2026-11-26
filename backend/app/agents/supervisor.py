"""Supervisor Agent：意图识别、任务拆解与分派。"""
from app.agents.common import record_step
from app.agents.state import AgentState
from app.llm.client import LLMClient

llm = LLMClient()

INTENT_LABEL = {
    "query_order": "查询订单",
    "query_logistics": "查询物流",
    "query_product": "查询商品",
    "query_refund": "查询退款",
    "return_request": "退货请求",
    "refund_request": "退款请求",
    "handoff": "转人工",
    "cross_domain": "跨领域任务",
    "chitchat": "闲聊",
}
DOMAIN_LABEL = {"product": "商品 Agent", "order": "订单 Agent", "aftersales": "售后 Agent"}


def supervisor_node(state: AgentState) -> dict:
    result = llm.classify_intent(state.get("user_input", ""))
    domains = list(result["domains"])
    active = domains.pop(0) if domains else None

    trace = list(state.get("trace", []))
    trace.append(f"supervisor: intent={result['intent']}, domains={result['domains']}")

    steps = record_step(
        state,
        "supervisor",
        "意图识别",
        f"用户问题：{state.get('user_input', '')[:40]}",
        f"模型判定为「{INTENT_LABEL.get(result['intent'], result['intent'])}」"
        f"（置信度 {result['confidence']:.2f}）",
    )
    if result["domains"]:
        steps = record_step(
            state | {"steps": steps},
            "supervisor",
            "任务分派",
            f"识别到 {len(result['domains'])} 个领域：{'、'.join(DOMAIN_LABEL.get(d, d) for d in result['domains'])}",
            f"首个执行节点 → {DOMAIN_LABEL.get(active, active) if active else '无'}",
        )

    return {
        "intent": result["intent"],
        "domains": domains,
        "active_domain": active,
        "order_id": result.get("order_id") or state.get("order_id"),
        "sku_id": result.get("sku_id") or state.get("sku_id"),
        "trace": trace,
        "steps": steps,
    }
