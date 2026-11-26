"""确定性业务规则引擎（AD-03：Rules 含 OWL + 动态规则）。

严格按 `资料包/03-状态机与业务规则.md` 的规则 ID 与顺序实现：
- R-RET-01~10 退货资格，短路返回首个失败规则；
- R-REF-01~07 退款校验（含幂等与审批阈值）；
- R-ESC-01~05 升级转人工出口。

规则由程序确定性执行，不交给 LLM 推断。
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.config import get_settings

settings = get_settings()
RULE_VERSION = "draft-2026-11-26"


@dataclass
class ReturnPolicy:
    """退货政策（草案值，真实政策待确认）。"""

    window_days: int = settings.return_window_days
    non_returnable_categories: tuple[str, ...] = ("虚拟商品", "生鲜", "定制商品")
    # 样例值：真实特殊商品清单待业务确认，见资料包/03
    special_product_ids: frozenset[str] = frozenset({"SKU-SPECIAL"})
    dispute_order_ids: frozenset[str] = frozenset()
    version: str = RULE_VERSION


@dataclass
class RuleOutcome:
    eligible: bool
    reason: str
    failed_rule_id: str | None = None
    refund_amount: float = 0.0
    need_approval: bool = False
    escalated: bool = False
    escalation_rule: str | None = None
    matched_rules: list[str] = field(default_factory=list)
    rule_version: str = RULE_VERSION


@dataclass
class RefundOutcome:
    valid: bool
    reason: str
    failed_rule_id: str | None = None
    need_approval: bool = False
    escalated: bool = False
    escalation_rule: str | None = None
    rule_version: str = RULE_VERSION


def refundable_amount(context: dict[str, Any]) -> float:
    """可退金额 = 实付 - 已退款。运费/优惠券处理待确认。"""
    order = context.get("order") or {}
    paid = float(order.get("paid_amount") or 0.0)
    refunded = 0.0
    for refund in context.get("refunds") or []:
        if refund.get("status") in ("REFUNDED", "REFUNDING"):
            refunded += float(refund.get("amount") or 0.0)
    return max(0.0, round(paid - refunded, 2))


def _escalate(outcome: RuleOutcome, rule: str, reason: str) -> RuleOutcome:
    outcome.eligible = False
    outcome.reason = reason
    outcome.escalated = True
    outcome.escalation_rule = rule
    return outcome


def evaluate_return(
    context: dict[str, Any],
    policy: ReturnPolicy | None = None,
    *,
    requested_sku_id: str | None = None,
    requested_qty: int = 1,
    now: datetime | None = None,
) -> RuleOutcome:
    """退货资格判定，按 R-RET-01 → 10 顺序短路。"""
    policy = policy or ReturnPolicy()
    current = now or datetime.utcnow()
    outcome = RuleOutcome(eligible=False, reason="", rule_version=policy.version)

    order = context.get("order") or {}
    payment = context.get("payment") or {}
    shipment = context.get("shipment") or {}
    items = context.get("items") or []
    product_map = context.get("product_map") or {}

    # R-RET-01 订单存在且有权访问
    if not order.get("order_id"):
        return _escalate(outcome, "R-ESC-01", "订单不存在或无权访问")
    outcome.matched_rules.append("R-RET-01")

    # R-RET-02 已完成支付
    paid_ok = payment.get("status") == "PAID" or order.get("payment_status") == "PAID"
    if not paid_ok:
        outcome.failed_rule_id = "R-RET-02"
        outcome.reason = "订单尚未完成支付"
        return _statutory_override(outcome, order)
    outcome.matched_rules.append("R-RET-02")

    # R-RET-03 已签收
    signed = shipment.get("status") == "SIGNED" or bool(order.get("signed_at"))
    if not signed:
        outcome.failed_rule_id = "R-RET-03"
        outcome.reason = "订单尚未签收"
        return _statutory_override(outcome, order)
    outcome.matched_rules.append("R-RET-03")

    # R-RET-04 商品符合退货政策
    target_items = [i for i in items if not requested_sku_id or i.get("sku_id") == requested_sku_id]
    if not target_items:
        outcome.failed_rule_id = "R-RET-04"
        outcome.reason = "退货商品不在订单明细中"
        return _statutory_override(outcome, order)
    for item in target_items:
        product = product_map.get(item.get("sku_id")) or {}
        category = product.get("category") or item.get("category") or ""
        if category in policy.non_returnable_categories:
            outcome.failed_rule_id = "R-RET-04"
            outcome.reason = f"{category}类商品不符合退货政策"
            return _statutory_override(outcome, order)
    outcome.matched_rules.append("R-RET-04")

    # R-RET-05 未超退货期限（起算点：签收日优先，否则下单日）
    start = shipment.get("signed_at") or order.get("signed_at") or order.get("created_at")
    if start:
        if isinstance(start, str):
            start = datetime.fromisoformat(start.replace("Z", "+00:00")).replace(tzinfo=None)
        elapsed_days = (current - start).days
        if elapsed_days > policy.window_days:
            outcome.failed_rule_id = "R-RET-05"
            outcome.reason = f"已超过 {policy.window_days} 天退货期限"
            return _statutory_override(outcome, order)
    outcome.matched_rules.append("R-RET-05")

    # R-RET-06 无重复退货申请
    if order.get("has_pending_return"):
        outcome.failed_rule_id = "R-RET-06"
        outcome.reason = "订单已有退货申请"
        return _statutory_override(outcome, order)
    outcome.matched_rules.append("R-RET-06")

    # R-RET-07 退货数量不超过可退数量
    for item in target_items:
        available = int(item.get("quantity") or 0) - int(item.get("returned_quantity") or 0)
        # 指定 SKU 时按请求数量校验；整单退货按剩余可退数量校验
        need = requested_qty if requested_sku_id else available
        if need > available:
            outcome.failed_rule_id = "R-RET-07"
            outcome.reason = "退货数量超出可退范围"
            return _statutory_override(outcome, order)
    outcome.matched_rules.append("R-RET-07")

    # R-RET-08 特殊商品需人工
    if any(i.get("sku_id") in policy.special_product_ids for i in target_items):
        return _escalate(outcome, "R-ESC-03", "特殊商品需人工审核")

    # R-RET-09 争议订单需人工
    if order.get("order_id") in policy.dispute_order_ids or order.get("dispute_type"):
        return _escalate(outcome, "R-ESC-03", "争议订单需人工处理")

    # R-RET-10 法规权利优先（兜底：不因内部规则排除法定权利）
    if order.get("statutory_right"):
        outcome.matched_rules.append("R-RET-10")

    outcome.eligible = True
    outcome.reason = "符合退货条件"
    outcome.refund_amount = refundable_amount(context)
    outcome.need_approval = outcome.refund_amount > settings.refund_auto_approve_limit
    return outcome


def _statutory_override(outcome: RuleOutcome, order: dict[str, Any]) -> RuleOutcome:
    """R-RET-10：法定权利相关（质量/安全问题）不走硬拒绝，转人工复核。"""
    if order.get("statutory_right") and order.get("dispute_type") in ("quality_issue", "safety_issue"):
        return _escalate(outcome, "R-ESC-03", "涉及法定权益，转人工复核")
    return outcome


def evaluate_refund(
    context: dict[str, Any],
    amount: float,
    *,
    idempotency_key: str | None = None,
    seen_keys: set[str] | None = None,
) -> RefundOutcome:
    """退款前校验：R-REF-01/02/06/07，幂等与审批。"""
    # R-REF-01 非负数
    if amount < 0:
        return RefundOutcome(False, "退款金额不能为负", "R-REF-01")

    # R-REF-02 不超过可退金额
    available = refundable_amount(context)
    if amount > available:
        return RefundOutcome(False, f"退款金额超过可退金额 {available}", "R-REF-02")

    # R-REF-03 幂等控制
    if idempotency_key and seen_keys and idempotency_key in seen_keys:
        return RefundOutcome(False, "重复请求，返回原结果", "R-REF-03")

    # R-REF-06 特殊金额转人工审批
    if amount > settings.refund_auto_approve_limit:
        return RefundOutcome(
            False,
            f"金额 {amount} 超过自动审批阈值 {settings.refund_auto_approve_limit}，需人工审批",
            "R-REF-06",
            need_approval=True,
        )

    # R-REF-07 权限校验由 Safety 层执行（见 harness/safety.py）
    return RefundOutcome(True, "校验通过")
