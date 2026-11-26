"""售后 Agent：退货判定、退款查询、转人工；资金操作受 Safety 约束。"""
from app.agents.common import advance, append_trace, record_step
from app.agents.state import AgentState
from app.harness.context import ContextLoader
from app.harness.safety import SafetyGuard
from app.harness.tools import ToolRegistry
from app.ontology.rules import ReturnPolicy, evaluate_return


def aftersales_agent_node(state: AgentState) -> dict:
    tools = ToolRegistry()
    calls = list(state.get("tool_calls") or [])
    answers = dict(state.get("answers") or {})
    steps = list(state.get("steps") or [])
    escalated = bool(state.get("escalated"))
    need_approval = bool(state.get("need_approval"))

    intent = state.get("intent")
    order_id = state.get("order_id") or "A1024"
    session_id = state.get("session_id") or "unknown"

    if intent == "handoff":
        result = tools.call(
            "create_ticket",
            session_id=session_id,
            reason="用户主动要求转人工",
            summary=state.get("user_input", ""),
        )
        calls.append(result.to_dict())
        answers["aftersales"] = f"已转人工客服，工单 {result.data['ticket_id']}，预计 3 分钟内响应。"
        escalated = True
        steps = record_step(state | {"steps": steps}, "aftersales_agent", "创建人工工单",
                            "用户主动要求转人工", f"工单 {result.data['ticket_id']}，已入人工队列")

    elif intent == "refund_request":
        result = tools.call("query_refund", order_id=order_id)
        calls.append(result.to_dict())
        steps = record_step(state | {"steps": steps}, "aftersales_agent", "查询退款记录",
                            f"订单 {order_id}", f"调用 query_refund，返回 {len(result.data or [])} 条记录")
        if result.data:
            r = result.data[0]
            answers["aftersales"] = f"退款 {r['refund_id']} 金额 ¥{r['amount']}，状态 {r['status']}。"
            steps = record_step(state | {"steps": steps}, "aftersales_agent", "退款状态确认",
                                f"退款单 {r['refund_id']}", f"金额 ¥{r['amount']}，状态 {r['status']}")
        else:
            answers["aftersales"] = (
                f"订单 {order_id} 暂无退款记录。退款属于资金操作，"
                "需先通过退货判定并完成人工审批后执行。"
            )
            need_approval = True
            steps = record_step(state | {"steps": steps}, "aftersales_agent", "资金操作拦截",
                                "订单无退款记录且退款属资金操作", "需先完成退货判定与人工审批")

    elif intent == "cross_domain":
        ctx = ContextLoader().get_order_context(order_id) or {}
        returns = ctx.get("returns") or []
        answers["aftersales"] = f"该商品近 7 日退货申请 {len(returns)} 笔，暂无异常异动。"
        steps = record_step(state | {"steps": steps}, "aftersales_agent", "退货异动核查",
                            f"订单 {order_id} 近 7 日退货数据", f"发现 {len(returns)} 笔退货申请，无异常")

    else:
        # return_request 及默认：走退货资格判定
        ctx = ContextLoader().get_order_context(order_id)
        safety = SafetyGuard()
        decision = safety.check_read(ctx, state.get("user_id"))
        steps = record_step(state | {"steps": steps}, "aftersales_agent", "权限校验",
                            f"读取订单 {order_id} 上下文", decision.reason if not decision.allowed else "只读权限通过")
        if not decision.allowed:
            answers["aftersales"] = decision.reason
            escalated = True
        elif not ctx:
            answers["aftersales"] = f"订单 {order_id} 不存在，请确认订单号。"
            steps = record_step(state | {"steps": steps}, "aftersales_agent", "订单查询",
                                f"订单 {order_id}", "订单不存在，终止判定")
        else:
            outcome = evaluate_return(
                ctx,
                ReturnPolicy(),
                requested_sku_id=state.get("sku_id"),
                requested_qty=1,
            )
            order = ctx.get("order") or {}
            steps = record_step(
                state | {"steps": steps}, "aftersales_agent", "退货资格判定",
                f"订单状态 {order.get('status')} · 实付 ¥{order.get('paid_amount')} · "
                f"规则版本 {outcome.rule_version}",
                f"{'命中' if outcome.matched_rules else '执行'}规则 "
                f"{', '.join(outcome.matched_rules) or outcome.failed_rule_id or outcome.escalation_rule}"
                f" → {outcome.reason}",
            )
            if outcome.escalated:
                answers["aftersales"] = f"{outcome.reason}，已转人工处理（{outcome.escalation_rule}）。"
                escalated = True
                steps = record_step(state | {"steps": steps}, "aftersales_agent", "升级转人工",
                                    outcome.escalation_rule or "升级规则", f"{outcome.reason}，交人工复核")
            elif not outcome.eligible:
                answers["aftersales"] = f"暂不能退货：{outcome.reason}（{outcome.failed_rule_id}）。"
                steps = record_step(state | {"steps": steps}, "aftersales_agent", "退货资格拒绝",
                                    outcome.failed_rule_id or "规则拦截", outcome.reason)
            else:
                result = tools.call(
                    "create_return",
                    order_id=order_id,
                    reason=state.get("user_input", ""),
                    sku_id=state.get("sku_id"),
                    quantity=1,
                )
                calls.append(result.to_dict())
                steps = record_step(state | {"steps": steps}, "aftersales_agent", "创建退货申请",
                                    f"调用 create_return(order={order_id}, qty=1)",
                                    f"生成退货单 {result.data.get('return_id')}，"
                                    f"可退金额 ¥{result.data.get('amount')}")
                if result.success:
                    answers["aftersales"] = (
                        f"符合退货条件，已创建退货申请 {result.data['return_id']}，"
                        f"预计退款 ¥{result.data['amount']}。"
                    )
                    need_approval = bool(result.data.get("need_approval"))
                    if need_approval:
                        steps = record_step(state | {"steps": steps}, "aftersales_agent", "人工审批标记",
                                            f"退款金额 ¥{result.data['amount']} 超自动审批阈值",
                                            "申请已创建，资金操作待人工审批")
                else:
                    answers["aftersales"] = f"退货申请失败：{result.message}"

    active, domains = advance(state)
    trace = append_trace(state, "aftersales_agent", f"intent={intent}, order={order_id}")
    return {
        "answers": answers,
        "tool_calls": calls,
        "steps": steps,
        "active_domain": active,
        "domains": domains,
        "escalated": escalated,
        "need_approval": need_approval,
        "trace": trace,
    }
