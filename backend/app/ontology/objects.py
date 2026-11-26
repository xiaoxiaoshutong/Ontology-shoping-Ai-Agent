"""Ontology Objects 的运行时投影。

这些模型是 `资料包/02-数据字典与字段映射.md` 中 10 类业务对象的 Python 表达，
供 Context 层组装统一业务上下文；ORM 定义见 app/models/entities.py。
"""
from datetime import datetime

from pydantic import BaseModel, Field


class CustomerVO(BaseModel):
    customer_id: str
    name: str
    level: str = "normal"


class ProductVO(BaseModel):
    product_id: str
    name: str
    category: str | None = None
    brand: str | None = None


class SKUVO(BaseModel):
    sku_id: str
    sku_code: str | None = None
    product_id: str
    price: float
    attributes: dict = Field(default_factory=dict)


class OrderItemVO(BaseModel):
    item_id: str
    sku_id: str
    product_name: str
    quantity: int
    unit_price: float
    returned_quantity: int = 0


class PaymentVO(BaseModel):
    payment_id: str
    amount: float
    status: str
    paid_at: datetime | None = None


class ShipmentVO(BaseModel):
    shipment_id: str
    tracking_no: str | None = None
    carrier: str | None = None
    status: str
    signed_at: datetime | None = None


class ReturnVO(BaseModel):
    return_id: str
    status: str
    reason: str | None = None
    amount: float = 0.0
    created_at: datetime | None = None


class OrderVO(BaseModel):
    order_id: str
    customer_id: str
    status: str
    payment_status: str
    total_amount: float
    paid_amount: float
    created_at: datetime
    signed_at: datetime | None = None
    has_pending_return: bool = False
    statutory_right: bool = False
    dispute_type: str | None = None


class OrderContext(BaseModel):
    """统一查询服务 `get_order_context` 的返回结构。"""

    order: OrderVO
    customer: CustomerVO | None = None
    items: list[OrderItemVO] = Field(default_factory=list)
    payment: PaymentVO | None = None
    shipment: ShipmentVO | None = None
    returns: list[ReturnVO] = Field(default_factory=list)
    product_map: dict[str, ProductVO] = Field(default_factory=dict)
    rule_version: str = "draft-2026-11-26"

    def to_rule_dict(self) -> dict:
        """转成规则引擎消费的扁平 dict（与 Mock/ORM 解耦）。"""
        return self.model_dump(mode="json")
