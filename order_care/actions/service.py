"""Service for creating and managing sensitive action requests — PRD FR-10 to FR-14."""

import hashlib
import json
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
    DatasetRelease,
    IdempotencyRecord,
    Order,
    Principal,
    SimulatedExecution,
    utc_now,
)
from order_care.orders.service import OrderService
from order_care.payments import get_payment_gateway
from order_care.quotes.service import QuoteService


class ActionService:
    def __init__(self):
        self.quotes = QuoteService()
        self.orders = OrderService()

    async def _verify_financial_ceiling(
        self,
        session: AsyncSession,
        order_id: str,
        new_amount_centavos: int,
    ) -> None:
        order_stmt = (
            select(Order)
            .where(Order.order_id == order_id)
            .with_for_update()
            .options(selectinload(Order.payments))
        )
        order = (await session.execute(order_stmt)).scalar_one_or_none()
        if order is None:
            raise HTTPException(404, "Đơn hàng không tồn tại.")

        total_paid = sum(p.payment_value_centavos for p in order.payments)

        past_refunds_stmt = (
            select(SimulatedExecution.amount_centavos)
            .join(
                ActionRequest,
                SimulatedExecution.request_id == ActionRequest.request_id,
            )
            .where(
                ActionRequest.order_id == order_id,
                SimulatedExecution.result_status == "simulated_succeeded",
            )
        )
        total_refunded = sum((await session.execute(past_refunds_stmt)).scalars().all())

        active_reserved_stmt = select(ActionRequest.amount_centavos).where(
            ActionRequest.order_id == order_id,
            ActionRequest.is_active == True,
        )
        active_reserved = sum(
            (await session.execute(active_reserved_stmt)).scalars().all()
        )

        if total_refunded + active_reserved + new_amount_centavos > total_paid:
            raise HTTPException(
                409, "Tổng tiền đề nghị vượt quá số tiền thanh toán của đơn."
            )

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

        # Kiểm tra trần tài chính và khóa dòng Order
        await self._verify_financial_ceiling(
            session, quote.order_id, quote.amount_centavos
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
        release_id = order_out.dataset_release_id
        if not release_id:
            release_id = await session.scalar(
                select(DatasetRelease.release_id).limit(1)
            )
        if not release_id:
            default_release = DatasetRelease(
                release_id="production_v1",
                dataset_name="Production Orders",
                version="1.0.0",
                license="proprietary",
                manifest_sha256="0" * 64,
                report_json="{}",
            )
            session.add(default_release)
            await session.flush()
            release_id = default_release.release_id

        # Phân tầng rủi ro: AMZ-ORD-CANCEL-PRE tự động thực thi 100% không cần người duyệt theo chuẩn Amazon Production
        is_auto_cancel = quote.policy_clause_id == "AMZ-ORD-CANCEL-PRE"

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
            status="approved" if is_auto_cancel else "pending_approval",
            version=1,
            is_active=not is_auto_cancel,
            approval_expires_at_utc=approval_expires,
            created_at_utc=now,
            updated_at_utc=now,
        )

        quote.status = "confirmed"
        session.add(action_request)

        if is_auto_cancel:
            # 1. Cập nhật trạng thái đơn hàng thành canceled
            db_order = await session.get(Order, quote.order_id)
            if db_order:
                db_order.order_status = "canceled"

            # 2. Hoàn tiền qua cổng thanh toán
            gw = get_payment_gateway()
            gw_result = await gw.process_refund(
                order_id=quote.order_id,
                amount_centavos=quote.amount_centavos,
                reason=quote.reason,
            )

            # 3. Ghi nhận bản ghi thực thi
            execution = SimulatedExecution(
                execution_id=f"exec_{uuid.uuid4().hex[:16]}",
                request_id=action_request.request_id,
                idempotency_key=f"idemp_auto_{uuid.uuid4().hex[:16]}",
                lease_owner=None,
                lease_expires_at_utc=None,
                retry_count=0,
                result_status="simulated_succeeded"
                if gw_result.success
                else "failed_final",
                amount_centavos=action_request.amount_centavos,
                error_message=gw_result.error_message,
                executed_at_utc=now,
            )
            session.add(execution)

        # Ghi nhận AuditEvent (M1-19)
        audit = AuditEvent(
            event_id=f"evt_{uuid.uuid4().hex[:16]}",
            trace_id=f"trc_{uuid.uuid4().hex[:16]}",
            actor_id=principal.principal_id,
            actor_role=principal.role,
            action="create_cancel_request",
            target_type="action_request",
            target_id=action_request.request_id,
            before_state_json=None,
            after_state_json=json.dumps(
                {
                    "status": action_request.status,
                    "order_id": action_request.order_id,
                    "amount_centavos": action_request.amount_centavos,
                    "auto_executed": is_auto_cancel,
                }
            ),
            created_at_utc=now,
        )
        session.add(audit)
        await session.flush()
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

        # Kiểm tra trần tài chính và khóa dòng Order
        await self._verify_financial_ceiling(
            session, quote.order_id, quote.amount_centavos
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
        release_id = order_out.dataset_release_id
        if not release_id:
            release_id = await session.scalar(
                select(DatasetRelease.release_id).limit(1)
            )
        if not release_id:
            default_release = DatasetRelease(
                release_id="production_v1",
                dataset_name="Production Orders",
                version="1.0.0",
                license="proprietary",
                manifest_sha256="0" * 64,
                report_json="{}",
            )
            session.add(default_release)
            await session.flush()
            release_id = default_release.release_id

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

        # Ghi nhận AuditEvent (M1-19)
        audit = AuditEvent(
            event_id=f"evt_{uuid.uuid4().hex[:16]}",
            trace_id=f"trc_{uuid.uuid4().hex[:16]}",
            actor_id=principal.principal_id,
            actor_role=principal.role,
            action="create_refund_request",
            target_type="action_request",
            target_id=action_request.request_id,
            before_state_json=None,
            after_state_json=json.dumps(
                {
                    "status": action_request.status,
                    "order_id": action_request.order_id,
                    "amount_centavos": action_request.amount_centavos,
                }
            ),
            created_at_utc=now,
        )
        session.add(audit)
        await session.flush()
        return action_request

    async def get_action_request(
        self,
        session: AsyncSession,
        principal: Principal,
        request_id: str,
    ) -> ActionRequest:
        stmt = (
            select(ActionRequest)
            .where(ActionRequest.request_id == request_id)
            .options(selectinload(ActionRequest.executions))
        )
        action_request = (await session.execute(stmt)).scalar_one_or_none()

        if action_request is None:
            raise HTTPException(404, "Không tìm thấy yêu cầu hành động.")

        if (
            principal.role == "customer"
            and action_request.principal_id != principal.principal_id
        ):
            raise HTTPException(404, "Không tìm thấy yêu cầu hành động.")

        # Truy vấn execution gần nhất cho request_id (M1-17)
        exec_stmt = (
            select(SimulatedExecution)
            .where(SimulatedExecution.request_id == request_id)
            .order_by(SimulatedExecution.executed_at_utc.desc())
            .limit(1)
        )
        latest_exec = (await session.execute(exec_stmt)).scalar_one_or_none()
        if latest_exec is not None:
            action_request.execution_status = latest_exec.result_status
        else:
            action_request.execution_status = "not_started"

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

        old_status = action_request.status
        action_request.status = "withdrawn"
        action_request.is_active = False
        action_request.updated_at_utc = utc_now()

        # Ghi nhận AuditEvent (M1-19)
        audit = AuditEvent(
            event_id=f"evt_{uuid.uuid4().hex[:16]}",
            trace_id=f"trc_{uuid.uuid4().hex[:16]}",
            actor_id=principal.principal_id,
            actor_role=principal.role,
            action="withdraw_request",
            target_type="action_request",
            target_id=action_request.request_id,
            before_state_json=json.dumps({"status": old_status}),
            after_state_json=json.dumps({"status": action_request.status}),
            created_at_utc=action_request.updated_at_utc,
        )
        session.add(audit)
        await session.flush()
        return action_request

    async def list_customer_requests(
        self,
        session: AsyncSession,
        principal: Principal,
        limit: int = 50,
    ) -> list[ActionRequest]:
        stmt = (
            select(ActionRequest)
            .where(ActionRequest.principal_id == principal.principal_id)
            .order_by(ActionRequest.created_at_utc.desc())
            .limit(limit)
        )
        return list((await session.execute(stmt)).scalars().all())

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

        stmt = (
            select(ActionRequest)
            .where(ActionRequest.request_id == request_id)
            .with_for_update()
        )
        action_request = (await session.execute(stmt)).scalar_one_or_none()
        if action_request is None:
            raise HTTPException(404, "Không tìm thấy yêu cầu hành động.")

        if action_request.status != "pending_approval":
            raise HTTPException(
                409,
                f"Chỉ có thể ra quyết định cho yêu cầu pending_approval (hiện tại: {action_request.status}).",
            )

        now = utc_now()
        if action_request.approval_expires_at_utc < now:
            action_request.status = "expired"
            action_request.is_active = False
            await session.flush()
            raise HTTPException(409, "Yêu cầu hành động đã quá hạn phê duyệt.")

        if payload.request_version != action_request.version:
            raise HTTPException(409, "Phiên bản yêu cầu không khớp.")

        decision_record = ApprovalDecision(
            decision_id=f"dec_{uuid.uuid4().hex[:16]}",
            request_id=action_request.request_id,
            request_version=action_request.version,
            approver_id=principal.principal_id,
            decision=payload.decision,
            reason=payload.reason,
            decided_at_utc=now,
        )

        old_status = action_request.status
        if payload.decision == "approved":
            action_request.status = "approved"
        elif payload.decision == "rejected":
            action_request.status = "rejected"
            action_request.is_active = False
        action_request.updated_at_utc = now

        # Ghi nhận AuditEvent (M1-19)
        audit = AuditEvent(
            event_id=f"evt_{uuid.uuid4().hex[:16]}",
            trace_id=f"trc_{uuid.uuid4().hex[:16]}",
            actor_id=principal.principal_id,
            actor_role=principal.role,
            action=f"{payload.decision}_action_request",
            target_type="action_request",
            target_id=action_request.request_id,
            before_state_json=json.dumps({"status": old_status}),
            after_state_json=json.dumps(
                {
                    "status": action_request.status,
                    "decision": payload.decision,
                    "version": action_request.version,
                }
            ),
            created_at_utc=now,
        )
        session.add(audit)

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
        # 1. Kiểm tra chống trùng tại cơ sở dữ liệu (M1-15)
        payload_hash = hashlib.sha256(
            f"{request_id}|{payload.idempotency_key}".encode()
        ).hexdigest()

        idemp_stmt = select(IdempotencyRecord).where(
            IdempotencyRecord.principal_id == principal.principal_id,
            IdempotencyRecord.scope == "executions",
            IdempotencyRecord.idempotency_key == payload.idempotency_key,
        )
        idemp_record = (await session.execute(idemp_stmt)).scalar_one_or_none()
        if idemp_record is not None:
            if idemp_record.request_payload_hash != payload_hash:
                raise HTTPException(
                    409, "Khóa chống trùng đã dùng cho nội dung yêu cầu khác."
                )
            saved_data = json.loads(idemp_record.response_body_json)
            execution = await session.get(
                SimulatedExecution, saved_data["execution_id"]
            )
            if execution is not None:
                return execution

        # 2. Khóa dòng và đọc yêu cầu
        req_stmt = (
            select(ActionRequest)
            .where(ActionRequest.request_id == request_id)
            .with_for_update()
        )
        action_request = (await session.execute(req_stmt)).scalar_one_or_none()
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

        # 3. Đọc đơn và kiểm tra trần tài chính trước thực thi
        order_stmt = (
            select(Order)
            .where(Order.order_id == action_request.order_id)
            .with_for_update()
            .options(selectinload(Order.payments))
        )
        order = (await session.execute(order_stmt)).scalar_one_or_none()
        if order is None:
            action_request.status = "needs_reconfirmation"
            action_request.is_active = False
            await session.flush()
            raise HTTPException(409, "Đơn hàng không tồn tại.")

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

        # 4. Quản lý bản ghi thực thi và quyền thực thi Lease (M1-16)
        exec_stmt = (
            select(SimulatedExecution)
            .where(SimulatedExecution.request_id == request_id)
            .with_for_update()
        )
        execution = (await session.execute(exec_stmt)).scalar_one_or_none()

        if execution is None:
            execution = SimulatedExecution(
                execution_id=f"exec_{uuid.uuid4().hex[:16]}",
                request_id=action_request.request_id,
                idempotency_key=payload.idempotency_key,
                lease_owner=principal.principal_id,
                lease_expires_at_utc=now + timedelta(minutes=5),
                retry_count=0,
                result_status="in_progress",
                amount_centavos=action_request.amount_centavos,
                executed_at_utc=now,
            )
            session.add(execution)
            await session.flush()
        else:
            if execution.result_status == "simulated_succeeded":
                return execution
            if (
                execution.result_status == "in_progress"
                and execution.lease_expires_at_utc
                and execution.lease_expires_at_utc > now
            ):
                raise HTTPException(
                    409, "Một tiến trình khác đang thực thi yêu cầu này."
                )
            if execution.retry_count >= 2:
                execution.result_status = "failed_final"
                action_request.status = "needs_reconfirmation"
                action_request.is_active = False
                await session.flush()
                raise HTTPException(
                    409, "Vượt quá 2 lần thử lại tự động; chuyển nhân viên."
                )
            execution.retry_count += 1
            execution.lease_owner = principal.principal_id
            execution.lease_expires_at_utc = now + timedelta(minutes=5)
            execution.result_status = "in_progress"
            await session.flush()

        # 5. Gọi PaymentGateway để thực hiện hoàn tiền tài chính thực tế
        gw = get_payment_gateway()
        gw_result = await gw.process_refund(
            order_id=order.order_id,
            amount_centavos=action_request.amount_centavos,
            reason=action_request.reason,
        )

        if action_request.action_type == "cancel":
            order.order_status = "canceled"

        execution.result_status = (
            "simulated_succeeded" if gw_result.success else "failed_final"
        )
        execution.error_message = gw_result.error_message
        execution.lease_owner = None
        execution.lease_expires_at_utc = None
        action_request.is_active = False
        action_request.updated_at_utc = now

        # Ghi nhận AuditEvent (M1-19)
        audit = AuditEvent(
            event_id=f"evt_{uuid.uuid4().hex[:16]}",
            trace_id=f"trc_{uuid.uuid4().hex[:16]}",
            actor_id=principal.principal_id,
            actor_role=principal.role,
            action=f"execute_{action_request.action_type}",
            target_type="order",
            target_id=order.order_id,
            before_state_json=f'{{"status": "{action_request.status}"}}',
            after_state_json=f'{{"order_status": "{order.order_status}", "amount": {action_request.amount_centavos}, "payment_status": "{gw_result.status}"}}',
            created_at_utc=now,
        )
        session.add(audit)

        # Ghi nhận IdempotencyRecord (M1-15)
        idemp = IdempotencyRecord(
            record_id=f"idemp_{uuid.uuid4().hex[:16]}",
            principal_id=principal.principal_id,
            scope="executions",
            idempotency_key=payload.idempotency_key,
            request_payload_hash=payload_hash,
            response_status_code=200 if gw_result.success else 500,
            response_body_json=json.dumps(
                {
                    "execution_id": execution.execution_id,
                    "refund_id": gw_result.refund_id,
                    "status": gw_result.status,
                }
            ),
            created_at_utc=now,
        )
        session.add(idemp)
        await session.flush()
        return execution
