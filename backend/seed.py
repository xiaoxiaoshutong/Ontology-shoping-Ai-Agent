"""种子数据脚本：真实模式（USE_MOCK_DATA=false）下把 A1024 等 Fixture 写入 PostgreSQL。

Mock 模式下无需执行，数据已在 app/harness/mock_data.py 中。
"""
import asyncio

from app.config import get_settings
from app.harness.mock_data import ORDERS
from app.models.database import init_db, get_session_factory
from app.models.entities import Customer, Order


async def main() -> None:
    settings = get_settings()
    if settings.use_mock_data:
        print("当前为 Mock 模式，无需写库。设置 USE_MOCK_DATA=false 后重试。")
        return

    await init_db()
    async with get_session_factory()() as session:
        customer = Customer(customer_id="C001", name="张三", level="normal")
        session.add(customer)
        for order_id, ctx in ORDERS.items():
            o = ctx["order"]
            session.add(
                Order(
                    order_id=order_id,
                    customer_id=o["customer_id"],
                    status=o["status"],
                    payment_status=o["payment_status"],
                    total_amount=o["total_amount"],
                    paid_amount=o["paid_amount"],
                    created_at=__import__("datetime").datetime.fromisoformat(o["created_at"]),
                    signed_at=(
                        __import__("datetime").datetime.fromisoformat(o["signed_at"])
                        if o.get("signed_at")
                        else None
                    ),
                )
            )
        await session.commit()
    print(f"已写入 {len(ORDERS)} 条订单种子数据。")


if __name__ == "__main__":
    asyncio.run(main())
