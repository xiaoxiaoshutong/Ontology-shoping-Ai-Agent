"""Tools 模块：6 个业务工具 + 幂等控制。

工具名与 PRD 中的能力/工具矩阵一致：
query_order / query_logistics / query_product / query_refund / create_return / create_ticket
另含资金操作 execute_refund（受 Safety 约束）。
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from app.harness import mock_data
from app.harness.context import ContextLoader
from app.ontology.rules import (
    ReturnPolicy,
    evaluate_refund,
    evaluate_return,
)


@dataclass
class ToolResult:
    tool: str
    success: bool
    data: Any
    message: str = ""

    def to_dict(self) -> dict:
        return {
            "tool": self.tool,
            "status": "success" if self.success else "failed",
            "result": self.data,
            "message": self.message,
        }


class ToolRegistry:
    def __init__(self, context: ContextLoader | None = None):
        self.context = context or ContextLoader()
        self._handlers: dict[str, Callable[..., ToolResult]] = {
            "query_order": self.query_order,
            "query_logistics": self.query_logistics,
            "query_product": self.query_product,
            "query_refund": self.query_refund,
            "create_return": self.create_return,
            "create_ticket": self.create_ticket,
            "execute_refund": self.execute_refund,
        }

    def call(self, name: str, **kwargs: Any) -> ToolResult:
        handler = self._handlers.get(name)
        if not handler:
            return ToolResult(name, False, None, f"未知工具: {name}")
        return handler(**kwargs)

    # ---------- 只读查询 ----------

    def query_order(self, order_id: str) -> ToolResult:
        ctx = self.context.get_order_context(order_id)
        if not ctx:
            return ToolResult("query_order", False, None, "订单不存在")
        return ToolResult("query_order", True, ctx["order"])

    def query_logistics(self, order_id: str) -> ToolResult:
        ctx = self.context.get_order_context(order_id)
        if not ctx:
            return ToolResult("query_logistics", False, None, "订单不存在")
        return ToolResult("query_logistics", True, ctx["shipment"])

    def query_product(self, sku_id: str) -> ToolResult:
        ctx = self.context.get_product_context(sku_id)
        if not ctx:
            return ToolResult("query_product", False, None, "SKU 不存在")
        return ToolResult("query_product", True, ctx)

    def query_refund(self, order_id: str) -> ToolResult:
        records = [r for r in mock_data.REFUND_RECORDS.values() if r.get("order_id") == order_id]
        return ToolResult("query_refund", True, records)

    # ---------- 写操作 ----------

    def create_return(
        self,
        order_id: str,
        reason: str = "不想要了",
        sku_id: str | None = None,
        quantity: int = 1,
    ) -> ToolResult:
        ctx = self.context.get_order_context(order_id)
        if not ctx:
            return ToolResult("create_return", False, None, "订单不存在")

        outcome = evaluate_return(ctx, ReturnPolicy(), requested_sku_id=sku_id, requested_qty=quantity)
        if outcome.escalated:
            return ToolResult("create_return", False, {"rule": outcome.escalation_rule}, outcome.reason)
        if not outcome.eligible:
            return ToolResult("create_return", False, {"rule": outcome.failed_rule_id}, outcome.reason)

        # 真实系统应调用售后中心创建退货申请；此处写回 mock 状态
        ctx["order"]["has_pending_return"] = True
        mock_data.ORDERS[order_id]["order"]["has_pending_return"] = True
        return ToolResult(
            "create_return",
            True,
            {
                "return_id": f"RET-{order_id}",
                "order_id": order_id,
                "status": "CREATED",
                "amount": outcome.refund_amount,
                "need_approval": outcome.need_approval,
                "rule_version": outcome.rule_version,
            },
            outcome.reason,
        )

    def create_ticket(self, session_id: str, reason: str, summary: str = "") -> ToolResult:
        ticket_id = f"TKT-{len(mock_data.TICKETS) + 1:04d}"
        mock_data.TICKETS[ticket_id] = {
            "ticket_id": ticket_id,
            "session_id": session_id,
            "reason": reason,
            "summary": summary,
            "created_at": datetime.utcnow().isoformat(),
            "sla_minutes": 3,
        }
        return ToolResult("create_ticket", True, mock_data.TICKETS[ticket_id], "已转人工")

    def execute_refund(
        self,
        order_id: str,
        amount: float,
        idempotency_key: str,
    ) -> ToolResult:
        """资金操作：幂等由本工具保证，权限/审批由 Safety 层前置校验。"""
        ctx = self.context.get_order_context(order_id)
        if not ctx:
            return ToolResult("execute_refund", False, None, "订单不存在")

        outcome = evaluate_refund(
            ctx,
            amount,
            idempotency_key=idempotency_key,
            seen_keys=mock_data.SEEN_IDEMPOTENCY_KEYS,
        )
        if not outcome.valid:
            return ToolResult(
                "execute_refund", False, {"rule": outcome.failed_rule_id}, outcome.reason
            )

        mock_data.SEEN_IDEMPOTENCY_KEYS.add(idempotency_key)
        refund_id = f"REF-{order_id}-{len(mock_data.REFUND_RECORDS) + 1:03d}"
        record = {
            "refund_id": refund_id,
            "order_id": order_id,
            "amount": amount,
            "status": "REFUNDED",
            "idempotency_key": idempotency_key,
            "created_at": datetime.utcnow().isoformat(),
        }
        mock_data.REFUND_RECORDS[refund_id] = record
        # 执行后复查（R-REF-05）
        verified = mock_data.REFUND_RECORDS.get(refund_id)
        return ToolResult("execute_refund", True, verified, "退款成功并复查通过")
