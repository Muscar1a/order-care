"""Tập lệnh dọn dẹp dữ liệu đơn hàng mẫu Olist 2018 trong PostgreSQL.

Giữ lại:
- Danh mục sản phẩm và phân loại (catalog products/categories)
- Tài khoản người dùng (principals)
- Chính sách và vector nhúng (policies, policy_clauses)
- Các bản ghi phát hành (dataset_releases, scenarios)

Xóa bỏ:
- simulated_executions
- action_requests
- support_cases
- order_items
- payment_components
- orders
"""

import asyncio
import sys
from pathlib import Path

# Thêm thư mục gốc vào PYTHONPATH
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

from sqlalchemy import delete, func, select

from order_care.db.models.actions import ActionRequest, SimulatedExecution
from order_care.db.models.orders import Order, OrderItem, PaymentComponent
from order_care.db.models.support import SupportCase
from order_care.db.session import async_session_factory


async def cleanup_demo_orders() -> None:
    async with async_session_factory() as session:
        # 1. Đếm số lượng trước khi xóa
        count_execs = (
            await session.scalar(select(func.count(SimulatedExecution.execution_id)))
            or 0
        )
        count_actions = (
            await session.scalar(select(func.count(ActionRequest.request_id))) or 0
        )
        count_cases = await session.scalar(select(func.count(SupportCase.case_id))) or 0
        count_items = await session.scalar(select(func.count(OrderItem.order_id))) or 0
        count_payments = (
            await session.scalar(select(func.count(PaymentComponent.order_id))) or 0
        )
        count_orders = await session.scalar(select(func.count(Order.order_id))) or 0

        print("Trạng thái trước khi dọn dẹp:")
        print(f"  - Simulated Executions: {count_execs}")
        print(f"  - Action Requests: {count_actions}")
        print(f"  - Support Cases: {count_cases}")
        print(f"  - Order Items: {count_items}")
        print(f"  - Payment Components: {count_payments}")
        print(f"  - Orders: {count_orders}")

        # 2. Xóa dữ liệu theo thứ tự ràng buộc khóa ngoại
        await session.execute(delete(SimulatedExecution))
        await session.execute(delete(ActionRequest))
        await session.execute(delete(SupportCase))
        await session.execute(delete(OrderItem))
        await session.execute(delete(PaymentComponent))
        await session.execute(delete(Order))

        await session.commit()

        # 3. Xác nhận sau khi xóa
        remaining_orders = await session.scalar(select(func.count(Order.order_id))) or 0
        print(f"Đã hoàn tất dọn dẹp. Số đơn hàng còn lại: {remaining_orders}")


if __name__ == "__main__":
    asyncio.run(cleanup_demo_orders())
