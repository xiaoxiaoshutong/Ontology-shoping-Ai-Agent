"""Mock 业务数据：以 A1024 为种子，覆盖核心与边界场景。

【脚手架边界】这些是合成数据，不是真实业务系统数据。
接真实业务系统时，替换 Context 层的数据源即可，规则与 Agent 逻辑不用改。
"""
from datetime import datetime, timedelta

NOW = datetime.utcnow()


def _days_ago(n: int) -> str:
    return (NOW - timedelta(days=n)).isoformat()


def _order(
    order_id: str,
    *,
    signed_days_ago: int | None,
    created_days_ago: int = 12,
    paid: bool = True,
    category: str = "服饰鞋包",
    sku_id: str = "SKU-1001",
    qty: int = 1,
    amount: float = 299.0,
    pending_return: bool = False,
    returned_qty: int = 0,
    special: bool = False,
    dispute: str | None = None,
    statutory: bool = False,
) -> dict:
    signed_at = _days_ago(signed_days_ago) if signed_days_ago is not None else None
    return {
        "order": {
            "order_id": order_id,
            "customer_id": "C001",
            "status": "SIGNED" if signed_at else "SHIPPED",
            "payment_status": "PAID" if paid else "UNPAID",
            "total_amount": amount,
            "paid_amount": amount if paid else 0.0,
            "created_at": _days_ago(created_days_ago),
            "signed_at": signed_at,
            "has_pending_return": pending_return,
            "statutory_right": statutory,
            "dispute_type": dispute,
        },
        "customer": {"customer_id": "C001", "name": "张三", "level": "normal"},
        "items": [
            {
                "item_id": f"IT-{order_id}-1",
                "sku_id": "SKU-SPECIAL" if special else sku_id,
                "product_name": "特殊商品" if special else "休闲运动鞋",
                "quantity": qty,
                "unit_price": amount,
                "returned_quantity": returned_qty,
                "category": "数码配件" if special else category,
            }
        ],
        "payment": {
            "payment_id": f"PAY-{order_id}",
            "amount": amount if paid else 0.0,
            "status": "PAID" if paid else "UNPAID",
            "paid_at": _days_ago(created_days_ago - 1) if paid else None,
        },
        "shipment": {
            "shipment_id": f"SHIP-{order_id}",
            "tracking_no": f"SF{order_id.replace('A', '')}88",
            "carrier": "顺丰速运",
            "status": "SIGNED" if signed_at else "IN_TRANSIT",
            "signed_at": signed_at,
        },
        "returns": [],
        "refunds": [],
        "product_map": {
            ("SKU-SPECIAL" if special else sku_id): {
                "product_id": "P-special" if special else "P1001",
                "name": "特殊商品" if special else "休闲运动鞋",
                "category": "数码配件" if special else category,
                "brand": "DEMO",
            }
        },
        "rule_version": "draft-2026-11-26",
    }


# 核心场景与边界场景
ORDERS: dict[str, dict] = {
    # 正常可退（种子场景）
    "A1024": _order("A1024", signed_days_ago=3, amount=299.0),
    # 未签收 → R-RET-03
    "A1025": _order("A1025", signed_days_ago=None),
    # 超退货期限 → R-RET-05
    "A1026": _order("A1026", signed_days_ago=15),
    # 特殊商品 → R-ESC-03
    "A1027": _order("A1027", signed_days_ago=2, special=True),
    # 大额需审批 → R-REF-06
    "A1028": _order("A1028", signed_days_ago=1, amount=1800.0),
    # 已有退货申请 → R-RET-06
    "A1029": _order("A1029", signed_days_ago=2, pending_return=True),
    # 质量问题（法定权利）但超期 → R-RET-10 转人工复核
    "A1030": _order("A1030", signed_days_ago=20, statutory=True, dispute="quality_issue"),
    # 未支付 → R-RET-02
    "A1031": _order("A1031", signed_days_ago=2, paid=False),
    # 部分已退 → 可退金额计算
    "A1032": _order("A1032", signed_days_ago=2, qty=2, amount=598.0, returned_qty=1),
}

# A1032：已退 1 件（¥299），用于校验部分退货的可退金额计算
ORDERS["A1032"]["refunds"] = [
    {
        "refund_id": "REF-A1032-001",
        "order_id": "A1032",
        "amount": 299.0,
        "status": "REFUNDED",
    }
]

# 商品/库存
PRODUCTS: dict[str, dict] = {
    "SKU-1001": {
        "sku_id": "SKU-1001",
        "sku_code": "SHOE-BLK-42",
        "product_id": "P1001",
        "product_name": "休闲运动鞋",
        "category": "服饰鞋包",
        "brand": "DEMO",
        "price": 299.0,
        "attributes": {"颜色": "黑", "尺码": "42"},
    },
    "SKU-SPECIAL": {
        "sku_id": "SKU-SPECIAL",
        "sku_code": "SPECIAL-001",
        "product_id": "P-special",
        "product_name": "特殊商品",
        "category": "数码配件",
        "brand": "DEMO",
        "price": 399.0,
        "attributes": {},
    },
}

INVENTORY: dict[str, dict] = {
    "SKU-1001": {"sku_id": "SKU-1001", "available": 42, "locked": 3, "warehouse": "华东仓"},
    "SKU-SPECIAL": {"sku_id": "SKU-SPECIAL", "available": 0, "locked": 0, "warehouse": "华东仓"},
}

# 退款幂等记录（脚手架内用内存模拟；真实系统应持久化）
SEEN_IDEMPOTENCY_KEYS: set[str] = set()
REFUND_RECORDS: dict[str, dict] = {}
TICKETS: dict[str, dict] = {}


# 初始快照：每次请求前重置，让演示场景可重复（真实系统不需要）
import copy

_INITIAL_ORDERS = copy.deepcopy(ORDERS)


def reset_mock_state() -> None:
    """把所有可变 Mock 状态恢复到初始值。"""
    ORDERS.clear()
    ORDERS.update(copy.deepcopy(_INITIAL_ORDERS))
    SEEN_IDEMPOTENCY_KEYS.clear()
    REFUND_RECORDS.clear()
    TICKETS.clear()
