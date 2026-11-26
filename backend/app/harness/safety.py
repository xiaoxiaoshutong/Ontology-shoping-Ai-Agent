"""Safety 模块：权限校验、审批门槛与异常转人工。

对应 R-AUTH-01~04、R-ESC-01~05。AD-02 下 Recovery/Verification 也在此兜底。
"""
from dataclasses import dataclass

from app.harness.context import ContextLoader
from app.ontology.rules import evaluate_refund


@dataclass
class SafetyDecision:
    allowed: bool
    reason: str
    need_approval: bool = False
    escalated: bool = False


class SafetyGuard:
    # 各 Agent 的工具权限（R-AUTH-03：默认无资金权限）
    AGENT_PERMISSIONS: dict[str, set[str]] = {
        "product_agent": {"query_product"},
        "order_agent": {"query_order", "query_logistics"},
        "aftersales_agent": {
            "query_order",
            "query_logistics",
            "query_product",
            "query_refund",
            "create_return",
            "create_ticket",
            "execute_refund",  # 仅审批通过后可用
        },
        "supervisor": {"query_order", "query_product"},
    }

    def __init__(self, context: ContextLoader | None = None):
        self.context = context or ContextLoader()

    def check_tool(self, agent: str, tool: str) -> SafetyDecision:
        allowed = self.AGENT_PERMISSIONS.get(agent, set())
        if tool not in allowed:
            return SafetyDecision(False, f"{agent} 无权调用 {tool}（R-AUTH-03）")
        return SafetyDecision(True, "允许")

    def check_read(self, context: dict | None, user_id: str | None) -> SafetyDecision:
        """R-AUTH-01：用户只能查本人订单；内部/运营调用（user_id=None）放行。"""
        if not context:
            return SafetyDecision(False, "订单不存在")
        if user_id and context["order"].get("customer_id") != user_id:
            return SafetyDecision(False, "无权访问他人订单（R-AUTH-01）", escalated=True)
        return SafetyDecision(True, "允许")

    def check_refund(
        self, context: dict, amount: float, idempotency_key: str
    ) -> SafetyDecision:
        """R-AUTH-02 + R-REF-06/07：资金操作前校验与审批门槛。"""
        outcome = evaluate_refund(
            context, amount, idempotency_key=idempotency_key, seen_keys=set()
        )
        if not outcome.valid:
            return SafetyDecision(
                False,
                outcome.reason,
                need_approval=outcome.need_approval,
                escalated=outcome.escalated,
            )
        return SafetyDecision(True, "资金操作校验通过")

    def should_escalate(self, reason: str) -> SafetyDecision:
        return SafetyDecision(False, reason, escalated=True)
