"""无需 pytest 的直接验证脚本：在受限环境下等价执行单测断言。

用法：source .venv/bin/activate && python smoke_test.py
"""
import copy

from app.harness import mock_data
from app.harness.context import ContextLoader
from app.ontology.rules import ReturnPolicy, evaluate_refund, evaluate_return
from app.agents.graph import run_agent
from app.main import app
from fastapi.testclient import TestClient

PASS = 0
FAIL = 0


def check(name: str, condition: bool) -> None:
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  PASS  {name}")
    else:
        FAIL += 1
        print(f"  FAIL  {name}")


def reset() -> None:
    mock_data.ORDERS.clear()
    mock_data.ORDERS.update(copy.deepcopy(ORDERS_SNAPSHOT))
    mock_data.REFUND_RECORDS.clear()
    mock_data.SEEN_IDEMPOTENCY_KEYS.clear()
    mock_data.TICKETS.clear()


ORDERS_SNAPSHOT = copy.deepcopy(mock_data.ORDERS)
ctx = ContextLoader()

print("\n[1] 规则引擎")
o = evaluate_return(ctx.get_order_context("A1024"))
check("A1024 可退且金额 299", o.eligible and o.refund_amount == 299.0 and not o.need_approval)
check("A1024 命中 R-RET-03", "R-RET-03" in o.matched_rules)
check("A1025 未签收 → R-RET-03", evaluate_return(ctx.get_order_context("A1025")).failed_rule_id == "R-RET-03")
check("A1026 超期 → R-RET-05", evaluate_return(ctx.get_order_context("A1026")).failed_rule_id == "R-RET-05")
o = evaluate_return(ctx.get_order_context("A1027"))
check("A1027 特殊商品 → R-ESC-03 转人工", o.escalated and o.escalation_rule == "R-ESC-03")
check("A1028 大额需审批", evaluate_return(ctx.get_order_context("A1028")).need_approval)
check("A1029 已有退货申请 → R-RET-06", evaluate_return(ctx.get_order_context("A1029")).failed_rule_id == "R-RET-06")
o = evaluate_return(ctx.get_order_context("A1030"))
check("A1030 法定权益转人工而非硬拒", o.escalated and o.failed_rule_id == "R-RET-05")
check("A1031 未支付 → R-RET-02", evaluate_return(ctx.get_order_context("A1031")).failed_rule_id == "R-RET-02")
check("A1032 部分退货可退金额 299", evaluate_return(ctx.get_order_context("A1032")).refund_amount == 299.0)
check("退款超额 → R-REF-02", evaluate_refund(ctx.get_order_context("A1024"), 500.0).failed_rule_id == "R-REF-02")
o = evaluate_refund(ctx.get_order_context("A1028"), 1800.0)
check("退款超阈值 → R-REF-06 需审批", o.failed_rule_id == "R-REF-06" and o.need_approval)
check("放宽政策窗口后可退", evaluate_return(ctx.get_order_context("A1026"), ReturnPolicy(window_days=30)).eligible)

print("\n[2] Agent 编排（LangGraph）")
reset()
r = run_agent("订单 A1024 可以退货吗？", "s-1")
check("退货请求路由售后 Agent", r["intent"] == "return_request" and "aftersales_agent" in "".join(r["trace"]))
check("退货申请已创建", "已创建退货申请" in r["answer"])
reset()
r = run_agent("订单 A1025 能退吗？", "s-2")
check("未签收优雅失败", "尚未签收" in r["answer"])
reset()
r = run_agent("帮我看看 SKU-1001 的库存和销售趋势，要不要补货", "s-3")
t = "".join(r["trace"])
check("跨领域任务经商品+订单 Agent", r["intent"] == "cross_domain" and "product_agent" in t and "order_agent" in t)
check("补货建议已生成", "补货" in r["answer"])
reset()
r = run_agent("我要转人工客服", "s-4")
check("转人工创建工单", r["intent"] == "handoff" and r["escalated"] and "TKT-0001" in r["answer"])
reset()
r = run_agent("查一下订单 A1024 的状态", "s-5")
check("订单查询路由订单 Agent", r["intent"] == "query_order" and "SIGNED" in r["answer"])

print("\n[3] API 冒烟")
reset()
client = TestClient(app)
check("根路径 200", client.get("/").status_code == 200)
check("根路径返回可用入口", "docs" in client.get("/").json())
check("健康检查 200", client.get("/health").status_code == 200)
resp = client.post("/api/chat", json={"message": "订单 A1024 什么状态？", "session_id": "s-api"})
check("对话接口 200", resp.status_code == 200)
check("对话接口返回答案", "SIGNED" in resp.json().get("answer", ""))

print(f"\n结果：{PASS} 通过 / {FAIL} 失败（共 {PASS + FAIL}）")
raise SystemExit(1 if FAIL else 0)
