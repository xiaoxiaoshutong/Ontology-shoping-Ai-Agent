"""Context 模块：统一业务上下文查询。

真实系统接入点：把 mock_data 替换成商品中心/订单中心/物流中心等 API 或 MCP 调用即可。
"""
import copy

from app.harness import mock_data


class ContextLoader:
    def get_order_context(self, order_id: str) -> dict | None:
        ctx = mock_data.ORDERS.get(order_id)
        return copy.deepcopy(ctx) if ctx else None

    def get_product_context(self, sku_id: str) -> dict | None:
        product = mock_data.PRODUCTS.get(sku_id)
        if not product:
            return None
        return {
            "product": copy.deepcopy(product),
            "inventory": copy.deepcopy(mock_data.INVENTORY.get(sku_id)),
        }

    def get_sales_trend(self, sku_id: str) -> dict:
        """补货场景用的销售趋势（合成数据）。"""
        return {
            "sku_id": sku_id,
            "daily_sales_7d": [12, 15, 9, 21, 18, 25, 30],
            "trend": "up",
            "estimated_days_to_stockout": 3,
        }

    def get_return_context(self, order_id: str) -> list[dict]:
        ctx = self.get_order_context(order_id)
        return ctx["returns"] if ctx else []
