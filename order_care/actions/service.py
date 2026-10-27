"""Service for creating and managing sensitive action requests — PRD FR-10."""

import uuid
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.db.models import ActionRequest, Principal, utc_now
from order_care.orders.service import OrderService
from order_care.quotes.service import QuoteService


class ActionService:
    def __init__(self):
        self.quotes = QuoteService()
        self.orders = OrderService()

    async def create_cancel_request(
        self,
        session: AsyncSession,
        principal: Principal,
        confirmation_token: str,
    ) -> ActionRequest:
        if principal.role != "customer":
            raise HTTPException(403, "Chỉ khách hàng mới có quyền tạo yêu cầu hủy.")

        quote = await self.quotes.get_valid_quote_by_token(
            session=session,
            principal=principal,
            confirmation_token=confirmation_token,
            expected_action_type="cancel",
        )

        order_out = await self.orders.get_order(session, principal, quote.order_id)

        if order_out.order_status in {"shipped", "delivered"}:
            raise HTTPException(
                422,
                "Đơn hàng đã bàn giao vận chuyển, không thể hủy tự phục vụ.",
            )

        active_stmt = select(ActionRequest).where(
            ActionRequest.order_id == quote.order_id,
            ActionRequest.is_active == True,
        )
        existing_active = (await session.execute(active_stmt)).scalar_one_or_none()
        if existing_active is not None:
            raise HTTPException(
                409,
                f"Đơn hàng đang có một đề nghị hoạt động chờ xử lý (mã: {existing_active.request_id}).",
            )

        now = utc_now()
        approval_expires = now + timedelta(hours=24)
        release_id = order_out.dataset_release_id or "m1-tests-v1"

        action_request = ActionRequest(
            request_id=f"req_{uuid.uuid4().hex[:16]}",
            order_id=quote.order_id,
            principal_id=principal.principal_id,
            dataset_release_id=release_id,
            scenario_id=order_out.scenario_id,
            action_type="cancel",
            amount_centavos=quote.amount_centavos,
            reason=quote.reason,
            policy_clause_id=quote.policy_clause_id,
            policy_version=quote.policy_version,
            quote_id=quote.quote_id,
            status="pending_approval",
            version=1,
            is_active=True,
            approval_expires_at_utc=approval_expires,
            created_at_utc=now,
            updated_at_utc=now,
        )

        quote.status = "confirmed"
        session.add(action_request)
        await session.flush()
        return action_request

    async def get_action_request(
        self,
        session: AsyncSession,
        principal: Principal,
        request_id: str,
    ) -> ActionRequest:
        stmt = select(ActionRequest).where(ActionRequest.request_id == request_id)
        action_request = (await session.execute(stmt)).scalar_one_or_none()

        if action_request is None:
            raise HTTPException(404, "Không tìm thấy yêu cầu hành động.")

        if (
            principal.role == "customer"
            and action_request.principal_id != principal.principal_id
        ):
            raise HTTPException(404, "Không tìm thấy yêu cầu hành động.")

        return action_request
