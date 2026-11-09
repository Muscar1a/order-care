import json
import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.db.models import AuditEvent, Principal, SupportCase, utc_now
from order_care.orders.service import OrderService
from order_care.support.schemas import SupportCaseCreateInput, SupportCaseUpdateInput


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

        if (
            payload.issue_type == "late_delivery"
            and order_output.order_status == "delivered"
        ):
            raise HTTPException(
                422,
                "Đơn hàng đã ghi nhận giao thành công. Vui lòng chọn loại vấn đề chưa nhận được hàng.",
            )
        elif (
            payload.issue_type == "delivered_not_received"
            and order_output.order_status != "delivered"
        ):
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

        # Ghi nhận AuditEvent (M1-19)
        audit = AuditEvent(
            event_id=f"evt_{uuid.uuid4().hex[:16]}",
            trace_id=f"trc_{uuid.uuid4().hex[:16]}",
            actor_id=principal.principal_id,
            actor_role=principal.role,
            action="create_support_case",
            target_type="support_case",
            target_id=case.case_id,
            before_state_json=None,
            after_state_json=json.dumps(
                {"status": case.status, "issue_type": case.issue_type}
            ),
            created_at_utc=now,
        )
        session.add(audit)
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

    async def list_customer_cases(
        self,
        session: AsyncSession,
        principal: Principal,
        limit: int = 50,
    ) -> list[SupportCase]:
        stmt = (
            select(SupportCase)
            .where(SupportCase.principal_id == principal.principal_id)
            .order_by(SupportCase.created_at_utc.desc())
            .limit(limit)
        )
        return list((await session.execute(stmt)).scalars().all())

    async def list_agent_cases(
        self,
        session: AsyncSession,
        principal: Principal,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[SupportCase]:
        if principal.role not in {
            "support_agent",
            "agent",
            "ops",
            "operator",
            "approver",
        }:
            raise HTTPException(
                403, "Chỉ nhân viên hoặc quản trị viên mới có quyền xem danh sách."
            )

        stmt = select(SupportCase).order_by(SupportCase.created_at_utc.desc())
        if status:
            stmt = stmt.where(SupportCase.status == status)
        stmt = stmt.limit(limit).offset(offset)
        return list((await session.execute(stmt)).scalars().all())

    async def update_support_case(
        self,
        session: AsyncSession,
        principal: Principal,
        case_id: str,
        payload: SupportCaseUpdateInput,
    ) -> SupportCase:
        if principal.role not in {"support_agent", "agent", "ops", "operator"}:
            raise HTTPException(
                403, "Chỉ nhân viên xử lý mới có quyền cập nhật trạng thái ca."
            )
        stmt = (
            select(SupportCase).where(SupportCase.case_id == case_id).with_for_update()
        )
        case = (await session.execute(stmt)).scalar_one_or_none()
        if case is None:
            raise HTTPException(404, "Không tìm thấy hồ sơ hỗ trợ.")
        old_status = case.status
        case.status = payload.status
        if payload.notes:
            existing_notes = case.notes or ""
            new_note_entry = f"[{utc_now().isoformat()}] {principal.principal_id}: {payload.notes.strip()}"
            case.notes = f"{existing_notes}\n{new_note_entry}".strip()
        case.updated_at_utc = utc_now()

        # Ghi nhận AuditEvent (M1-19)
        audit = AuditEvent(
            event_id=f"evt_{uuid.uuid4().hex[:16]}",
            trace_id=f"trc_{uuid.uuid4().hex[:16]}",
            actor_id=principal.principal_id,
            actor_role=principal.role,
            action="update_support_case",
            target_type="support_case",
            target_id=case.case_id,
            before_state_json=json.dumps({"status": old_status}),
            after_state_json=json.dumps({"status": case.status}),
            created_at_utc=case.updated_at_utc,
        )
        session.add(audit)
        await session.flush()
        return case
