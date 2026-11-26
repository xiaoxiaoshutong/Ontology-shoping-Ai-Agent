"""规则引擎单测：覆盖 R-RET / R-REF 关键分支。"""
from app.harness.context import ContextLoader
from app.ontology.rules import ReturnPolicy, evaluate_refund, evaluate_return

ctx_loader = ContextLoader()


def test_a1024_eligible():
    outcome = evaluate_return(ctx_loader.get_order_context("A1024"))
    assert outcome.eligible is True
    assert outcome.refund_amount == 299.0
    assert outcome.need_approval is False
    assert "R-RET-03" in outcome.matched_rules


def test_a1025_unsigned_fails_ret03():
    outcome = evaluate_return(ctx_loader.get_order_context("A1025"))
    assert outcome.eligible is False
    assert outcome.failed_rule_id == "R-RET-03"


def test_a1026_expired_fails_ret05():
    outcome = evaluate_return(ctx_loader.get_order_context("A1026"))
    assert outcome.failed_rule_id == "R-RET-05"


def test_a1027_special_escalates():
    outcome = evaluate_return(ctx_loader.get_order_context("A1027"))
    assert outcome.escalated is True
    assert outcome.escalation_rule == "R-ESC-03"


def test_a1028_large_amount_needs_approval():
    outcome = evaluate_return(ctx_loader.get_order_context("A1028"))
    assert outcome.eligible is True
    assert outcome.need_approval is True


def test_a1029_pending_return_fails_ret06():
    outcome = evaluate_return(ctx_loader.get_order_context("A1029"))
    assert outcome.failed_rule_id == "R-RET-06"


def test_a1030_statutory_right_escalates_not_reject():
    """R-RET-10：法定权益不硬拒绝，转人工复核。"""
    outcome = evaluate_return(ctx_loader.get_order_context("A1030"))
    assert outcome.escalated is True
    assert outcome.failed_rule_id == "R-RET-05"  # 命中超期但被法规覆盖


def test_a1031_unpaid_fails_ret02():
    outcome = evaluate_return(ctx_loader.get_order_context("A1031"))
    assert outcome.failed_rule_id == "R-RET-02"


def test_partial_returned_refundable_amount():
    outcome = evaluate_return(ctx_loader.get_order_context("A1032"))
    assert outcome.refund_amount == 299.0  # 598 实付 - 299 已退


def test_refund_exceeds_available_fails_ref02():
    ctx = ctx_loader.get_order_context("A1024")
    outcome = evaluate_refund(ctx, 500.0)
    assert outcome.valid is False
    assert outcome.failed_rule_id == "R-REF-02"


def test_refund_above_threshold_needs_approval():
    ctx = ctx_loader.get_order_context("A1028")
    outcome = evaluate_refund(ctx, 1800.0)
    assert outcome.failed_rule_id == "R-REF-06"
    assert outcome.need_approval is True


def test_policy_window_override():
    """自定义政策窗口可放宽期限判定。"""
    policy = ReturnPolicy(window_days=30)
    outcome = evaluate_return(ctx_loader.get_order_context("A1026"), policy)
    assert outcome.eligible is True
