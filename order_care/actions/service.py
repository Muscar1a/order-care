"""Service for creating and managing sensitive action requests — PRD FR-10 to FR-14."""

import uuid
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from order_care.actions.schemas import (
    ApprovalDecisionInput,
    ExecuteActionInput,
)
from order_care.db.models import (
    ActionRequest,
    ApprovalDecision,
    AuditEvent,
    Order,
    Principal,
    SimulatedExecution,
    utc_now,
)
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

    async def create_refund_request(
        self,
        session: AsyncSession,
        principal: Principal,
        confirmation_token: str,
    ) -> ActionRequest:
        if principal.role != "customer":
            raise HTTPException(
                403, "Chỉ khách hàng mới có quyền tạo yêu cầu hoàn tiền."
            )

        quote = await self.quotes.get_valid_quote_by_token(
            session=session,
            principal=principal,
            confirmation_token=confirmation_token,
            expected_action_type="refund",
        )

        order_out = await self.orders.get_order(session, principal, quote.order_id)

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
            action_type="refund",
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

    async def withdraw_request(
        self,
        session: AsyncSession,
        principal: Principal,
        request_id: str,
    ) -> ActionRequest:
        action_request = await self.get_action_request(session, principal, request_id)

        if (
            principal.role != "customer"
            or action_request.principal_id != principal.principal_id
        ):
            raise HTTPException(403, "Chỉ chủ đơn mới có quyền rút đề nghị.")

        if action_request.status != "pending_approval":
            raise HTTPException(
                409,
                f"Không thể rút đề nghị ở trạng thái {action_request.status}.",
            )

        action_request.status = "withdrawn"
        action_request.is_active = False
        action_request.updated_at_utc = utc_now()
        await session.flush()
        return action_request

    async def list_pending_approvals(
        self,
        session: AsyncSession,
        principal: Principal,
        status: str = "pending_approval",
        limit: int = 50,
        offset: int = 0,
    ) -> list[ActionRequest]:
        if principal.role != "approver":
            raise HTTPException(403, "Chỉ người duyệt mới có quyền truy cập danh sách.")

        stmt = (
            select(ActionRequest)
            .where(ActionRequest.status == status)
            .order_by(ActionRequest.created_at_utc.asc())
            .limit(limit)
            .offset(offset)
        )
        return list((await session.execute(stmt)).scalars().all())

    async def submit_approval_decision(
        self,
        session: AsyncSession,
        principal: Principal,
        request_id: str,
        payload: ApprovalDecisionInput,
    ) -> ApprovalDecision:
        if principal.role != "approver":
            raise HTTPException(403, "Chỉ người duyệt mới có quyền đưa ra quyết định.")

        stmt = select(ActionRequest).where(ActionRequest.request_id == request_id)
        action_request = (await session.execute(stmt)).scalar_one_or_none()
        if action_request is None:
            raise HTTPException(404, "Không tìm thấy yêu cầu hành động.")

        now = utc_now()
        if (
            action_request.status != "pending_approval"
            or action_request.approval_expires_at_utc < now
        ):
            if (
                action_request.status == "pending_approval"
                and action_request.approval_expires_at_utc < now
            ):
                action_request.status = "expired"
                action_request.is_active = False
                await session.flush()
            raise HTTPException(
                409,
                f"Đề nghị không ở trạng thái chờ duyệt (trạng thái: {action_request.status}).",
            )

        if action_request.version != payload.request_version:
            raise HTTPException(
                409,
                f"Phiên bản yêu cầu ({payload.request_version}) không khớp phiên bản hiện tại ({action_request.version}).",
            )

        decision_record = ApprovalDecision(
            decision_id=f"dec_{uuid.uuid4().hex[:16]}",
            request_id=action_request.request_id,
            request_version=action_request.version,
            approver_id=principal.principal_id,
            decision=payload.decision,
            reason=payload.reason.strip(),
            decided_at_utc=now,
        )

        action_request.status = payload.decision
        if payload.decision == "rejected":
            action_request.is_active = False
        action_request.updated_at_utc = now

        try:
            session.add(decision_record)
            await session.flush()
        except IntegrityError:
            raise HTTPException(409, "Quyết định duyệt cho phiên bản này đã tồn tại.")

        return decision_record

    async def execute_approved_request(
        self,
        session: AsyncSession,
        principal: Principal,
        request_id: str,
        payload: ExecuteActionInput,
    ) -> SimulatedExecution:
        # 1. Kiểm tra khóa chống trùng
        stmt_exec = select(SimulatedExecution).where(
            SimulatedExecution.idempotency_key == payload.idempotency_key
        )
        existing_exec = (await session.execute(stmt_exec)).scalar_one_or_none()
        if existing_exec is not None:
            if existing_exec.request_id == request_id:
                return existing_exec
            raise HTTPException(
                409, "Khóa chống trùng đã được sử dụng cho yêu cầu khác."
            )

        # 2. Đọc đề nghị
        stmt = select(ActionRequest).where(ActionRequest.request_id == request_id)
        action_request = (await session.execute(stmt)).scalar_one_or_none()
        if action_request is None:
            raise HTTPException(404, "Không tìm thấy yêu cầu hành động.")

        if action_request.status != "approved":
            raise HTTPException(
                409,
                f"Chỉ đề nghị đã duyệt mới có thể thực thi (trạng thái: {action_request.status}).",
            )

        now = utc_now()
        if action_request.approval_expires_at_utc < now:
            action_request.status = "expired"
            action_request.is_active = False
            await session.flush()
            raise HTTPException(409, "Quyết định duyệt đã quá hạn hiệu lực.")

        # 3. Đọc đơn hàng và kiểm tra điều kiện tài chính (M1-12)
        order_stmt = (
            select(Order)
            .where(Order.order_id == action_request.order_id)
            .options(selectinload(Order.payments))
        )
        order = (await session.execute(order_stmt)).scalar_one_or_none()
        if order is None:
            action_request.status = "needs_reconfirmation"
            action_request.is_active = False
            await session.flush()
            raise HTTPException(409, "Đơn hàng không còn tồn tại.")

        # Tính tổng tiền đã hoàn thành công trước đó
        past_refunds_stmt = (
            select(SimulatedExecution.amount_centavos)
            .join(
                ActionRequest,
                SimulatedExecution.request_id == ActionRequest.request_id,
            )
            .where(
                ActionRequest.order_id == order.order_id,
                SimulatedExecution.result_status == "simulated_succeeded",
            )
        )
        past_refunds = list((await session.execute(past_refunds_stmt)).scalars().all())
        total_refunded = sum(past_refunds)
        total_paid = sum(p.payment_value_centavos for p in order.payments)

        if total_refunded + action_request.amount_centavos > total_paid:
            action_request.status = "needs_reconfirmation"
            action_request.is_active = False
            await session.flush()
            raise HTTPException(
                409, "Tổng tiền hoàn vượt quá số tiền thanh toán của đơn."
            )

        # 4. Ghi nhận thực thi mô phỏng và cập nhật đơn (M1-13)
        if action_request.action_type == "cancel":
            order.order_status = "canceled"

        action_request.is_active = False
        action_request.updated_at_utc = now

        execution = SimulatedExecution(
            execution_id=f"exec_{uuid.uuid4().hex[:16]}",
            request_id=action_request.request_id,
            idempotency_key=payload.idempotency_key,
            result_status="simulated_succeeded",
            amount_centavos=action_request.amount_centavos,
            executed_at_utc=now,
        )
        session.add(execution)

        # 5. Ghi nhật ký kiểm toán trong cùng giao dịch
        audit = AuditEvent(
            event_id=f"evt_{uuid.uuid4().hex[:16]}",
            trace_id=f"trc_{uuid.uuid4().hex[:16]}",
            actor_id=principal.principal_id,
            actor_role=principal.role,
            action=f"execute_{action_request.action_type}",
            target_type="order",
            target_id=order.order_id,
            before_state_json=f'{{"status": "{action_request.status}"}}',
            after_state_json=f'{{"order_status": "{order.order_status}", "amount": {action_request.amount_centavos}}}',
            created_at_utc=now,
        )
        session.add(audit)
        await session.flush()
        return execution
