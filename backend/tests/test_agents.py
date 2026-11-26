"""Agent 编排单测：路由、跨领域与转人工。"""
from app.agents.graph import run_agent


def test_return_request_routes_to_aftersales():
    result = run_agent("订单 A1024 可以退货吗？", "s-test-1")
    assert result["intent"] == "return_request"
    assert "aftersales_agent" in "".join(result["trace"])
    assert "已创建退货申请" in result["answer"]


def test_unsigned_order_fails_gracefully():
    result = run_agent("订单 A1025 能退吗？", "s-test-2")
    assert "尚未签收" in result["answer"]


def test_cross_domain_product_and_order():
    result = run_agent("帮我看看 SKU-1001 的库存和销售趋势，要不要补货", "s-test-3")
    assert result["intent"] == "cross_domain"
    assert "product_agent" in "".join(result["trace"])
    assert "order_agent" in "".join(result["trace"])
    assert "补货" in result["answer"]


def test_handoff_creates_ticket():
    result = run_agent("我要转人工客服", "s-test-4")
    assert result["intent"] == "handoff"
    assert result["escalated"] is True
    assert "工单 TKT-0001" in result["answer"]


def test_query_order_route():
    result = run_agent("查一下订单 A1024 的状态", "s-test-5")
    assert result["intent"] == "query_order"
    assert "SIGNED" in result["answer"]
