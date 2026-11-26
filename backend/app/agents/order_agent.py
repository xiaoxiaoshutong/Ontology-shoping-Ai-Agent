"""订单 Agent：只读订单中心与物流，无资金操作权限。"""
from app.agents.common import advance, append_trace, record_step
from app.agents.state import AgentState
from app.harness.context import ContextLoader
from app.harness.safety import SafetyGuard
from app.harness.tools import ToolRegistry


def order_agent_node(state: AgentState) -> dict:
    tools = ToolRegistry()
    calls = list(state.get("tool_calls") or [])
    answers = dict(state.get("answers") or {})
    escalated = bool(state.get("escalated"))

    order_id = state.get("order_id") or "A1024"
    intent = state.get("intent")
    steps: list[dict] = []

    # 跨领域任务：销售趋势与库存预警
    if intent == "cross_domain":
        context = ContextLoader()
        ctx = context.get_order_context(order_id) or {}
        sku_id = state.get("sku_id") or "SKU-1001"
        trend = context.get_sales_trend(sku_id)
        product = context.get_product_context(sku_id) or {}
        inv = product.get("inventory") or {}
        steps = record_step(
            state, "order_agent", "销售趋势分析",
            f"调用 get_sales_trend({sku_id}) + 读取库存",
            f"近 7 日呈{trend['trend']}趋势，预计 {trend['estimated_days_to_stockout']} 天内缺货",
        )
        answers["order"] = (
            f"近 7 日 {sku_id} 销量呈{trend['trend']}趋势（日均约 18 件），"
            f"当前可用库存 {inv.get('available', '未知')} 件，"
            f"预计 {trend['estimated_days_to_stockout']} 天内缺货，建议补货。"
        )
        steps = record_step(
            state | {"steps": steps}, "order_agent", "补货建议",
            f"日均约 18 件 · 可用库存 {inv.get('available', '未知')} 件",
            f"预计 {trend['estimated_days_to_stockout']} 天内缺货，建议补货",
        )
        trace = append_trace(state, "order_agent", "sales_trend + inventory")
    else:
        ctx = ContextLoader().get_order_context(order_id)
        safety = SafetyGuard()
        decision = safety.check_read(ctx, state.get("user_id"))
        steps = record_step(
            state, "order_agent", "权限校验",
            f"读取订单 {order_id}", decision.reason if not decision.allowed else "只读权限通过",
        )
        if not decision.allowed:
            answers["order"] = decision.reason
            escalated = True
        elif intent == "query_logistics":
            result = tools.call("query_logistics", order_id=order_id)
            calls.append(result.to_dict())
            steps = record_step(
                state | {"steps": steps}, "order_agent", "查询物流",
                f"调用 query_logistics(order={order_id})", result.message or "物流状态已取得",
            )
            if result.success:
                s = result.data
                answers["order"] = (
                    f"订单 {order_id} 物流状态 {s['status']}，"
                    f"承运商 {s.get('carrier')}，运单号 {s.get('tracking_no')}。"
                )
                steps = record_step(
                    state | {"steps": steps}, "order_agent", "物流信息汇总",
                    f"状态 {s['status']} · {s.get('carrier')}", f"运单号 {s.get('tracking_no')}",
                )
            else:
                answers["order"] = f"物流查询失败：{result.message}"
        else:
            result = tools.call("query_order", order_id=order_id)
            calls.append(result.to_dict())
            steps = record_step(
                state | {"steps": steps}, "order_agent", "查询订单",
                f"调用 query_order(order={order_id})", result.message or "订单数据已取得",
            )
            if result.success:
                o = result.data
                answers["order"] = (
                    f"订单 {order_id} 状态 {o['status']}，"
                    f"实付 ¥{o['paid_amount']}，下单时间 {o['created_at'][:10]}。"
                )
                steps = record_step(
                    state | {"steps": steps}, "order_agent", "订单信息汇总",
                    f"状态 {o['status']} · 实付 ¥{o['paid_amount']}", f"下单时间 {o['created_at'][:10]}",
                )
            else:
                answers["order"] = f"订单查询失败：{result.message}"
        trace = append_trace(state, "order_agent", f"query({order_id})")

    active, domains = advance(state)
    return {
        "answers": answers,
        "tool_calls": calls,
        "steps": steps,
        "active_domain": active,
        "domains": domains,
        "escalated": escalated,
        "trace": trace,
    }
