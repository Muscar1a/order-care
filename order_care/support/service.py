import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.db.models import Principal, SupportCase, utc_now
from order_care.orders.service import OrderService
from order_care.support.schemas import SupportCaseCreateInput


class SupportCaseService:
    def __init__(self):
        self.orders = OrderService()

    async def create_support_case(
        self,
        session: AsyncSession,
        principal: Principal,
        order_id: str,
        payload: SupportCaseCreateInput,
    ) -> SupportCase:
        if principal.role != "customer":
            raise HTTPException(403, "Chỉ khách hàng mới có quyền tạo ca hỗ trợ.")

        order_output = await self.orders.get_order(session, principal, order_id)

        if payload.issue_type == "late_delivery":
            if order_output.order_status == "delivered":
                raise HTTPException(
                    422,
                    "Đơn hàng đã ghi nhận giao thành công. Vui lòng chọn loại vấn đề chưa nhận được hàng.",
                )
        elif payload.issue_type == "delivered_not_received":
            if order_output.order_status != "delivered":
                raise HTTPException(
                    422,
                    "Đơn hàng chưa ở trạng thái đã giao.",
                )

        stmt = select(SupportCase).where(
            SupportCase.order_id == order_id,
            SupportCase.issue_type == payload.issue_type,
            SupportCase.status.in_(
                ["open", "in_progress", "waiting_customer", "waiting_approval"]
            ),
        )
        existing = (await session.execute(stmt)).scalar_one_or_none()
        if existing is not None:
            return existing

        now = utc_now()
        case = SupportCase(
            case_id=f"case_{uuid.uuid4().hex[:16]}",
            order_id=order_id,
            principal_id=principal.principal_id,
            scenario_id=order_output.scenario_id,
            issue_type=payload.issue_type,
            source="customer",
            status="open",
            notes=payload.notes,
            created_at_utc=now,
            updated_at_utc=now,
        )
        session.add(case)
        await session.flush()
        return case

    async def get_support_case(
        self, session: AsyncSession, principal: Principal, case_id: str
    ) -> SupportCase:
        stmt = select(SupportCase).where(SupportCase.case_id == case_id)
        case = (await session.execute(stmt)).scalar_one_or_none()
        if case is None:
            raise HTTPException(404, "Không tìm thấy hồ sơ hỗ trợ.")

        if principal.role == "customer" and case.principal_id != principal.principal_id:
            raise HTTPException(404, "Không tìm thấy hồ sơ hỗ trợ.")

        return case
