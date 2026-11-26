"""商品 Agent：只读商品中心与库存，无退款/支付权限。"""
from app.agents.common import advance, append_trace, record_step
from app.agents.state import AgentState
from app.harness.tools import ToolRegistry


def product_agent_node(state: AgentState) -> dict:
    tools = ToolRegistry()
    calls = list(state.get("tool_calls") or [])
    answers = dict(state.get("answers") or {})

    sku_id = state.get("sku_id") or "SKU-1001"
    result = tools.call("query_product", sku_id=sku_id)
    calls.append(result.to_dict())
    steps = record_step(
        state,
        "product_agent",
        "查询商品与库存",
        f"调用 query_product(sku={sku_id})",
        f"返回{'成功' if result.success else '失败'}：{result.message or '商品与库存数据已取得'}",
    )

    if result.success:
        product = result.data["product"]
        inventory = result.data.get("inventory") or {}
        answers["product"] = (
            f"{product['product_name']}（{sku_id}，编码 {product.get('sku_code')}）"
            f"售价 ¥{product['price']}，{product.get('category')}类；"
            f"可用库存 {inventory.get('available', '未知')} 件。"
        )
        steps = record_step(
            state | {"steps": steps}, "product_agent", "商品信息汇总",
            f"{product['product_name']} · {product.get('category')}",
            f"售价 ¥{product['price']}，可用库存 {inventory.get('available', '未知')} 件",
        )
    else:
        answers["product"] = f"商品查询失败：{result.message}"

    active, domains = advance(state)
    trace = append_trace(state, "product_agent", f"query_product({sku_id})")
    return {
        "answers": answers,
        "tool_calls": calls,
        "steps": steps,
        "active_domain": active,
        "domains": domains,
        "trace": trace,
    }
