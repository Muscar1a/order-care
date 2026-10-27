"""Tests for action request lifecycle, approvals, pre-execution verification, and simulated execution — PRD §9, FR-11 to FR-14, M1-09 to M1-13."""

import secrets
import uuid
from datetime import timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from order_care.actions.schemas import (
    ApprovalDecisionInput,
    ExecuteActionInput,
    RefundRequestInput,
)
from order_care.actions.service import ActionService
from order_care.db.models import (
    ActionQuote,
    ActionRequest,
    AuditEvent,
    Order,
    OrderItem,
    PaymentComponent,
    Principal,
    Scenario,
    SimulatedExecution,
    utc_now,
)
from order_care.quotes.schemas import QuoteCreateInput
from order_care.quotes.service import QuoteService


@pytest.fixture
async def seeded_lifecycle(db_session):
    suffix = uuid.uuid4().hex

    customer = Principal(
        principal_id=f"p_cust_{suffix}",
        username=f"u_cust_{suffix}",
        password_hash="unused",
        role="customer",
        full_name="Lifecycle Customer",
        customer_id_mapping=f"c_{suffix}",
    )

    approver = Principal(
        principal_id=f"p_appr_{suffix}",
        username=f"u_appr_{suffix}",
        password_hash="unused",
        role="approver",
        full_name="Lifecycle Approver",
    )

    scenario = Scenario(
        scenario_id=f"s_{suffix}",
        scenario_name="Lifecycle fixture",
        description="Synthetic lifecycle test data",
        source_type="synthetic",
        dataset_release_id="m1-tests-v1",
        generator_version="m1-09-v1",
        generator_seed=1,
        business_time="2018-05-17 12:00:00",
        modified_fields_json="{}",
        expected_flow="refund",
    )

    db_session.add_all([customer, approver, scenario])
    await db_session.flush()

    # Đơn 1: Canceled order có thanh toán, đủ điều kiện refund theo POL-07
    order_canceled = Order(
        order_id=f"o_cancel_{suffix}",
        customer_id=customer.customer_id_mapping,
        order_status="canceled",
        order_purchase_timestamp="2018-05-01 10:00:00",
        order_approved_at="2018-05-01 10:15:00",
        order_delivered_carrier_date=None,
        order_delivered_customer_date=None,
        order_estimated_delivery_date="2018-05-20 00:00:00",
        source_type="synthetic",
        is_scenario_override=True,
        dataset_release_id="m1-tests-v1",
        scenario_id=scenario.scenario_id,
        items=[
            OrderItem(
                order_item_id=1,
                product_id="prod_ref_1",
                seller_id="seller_1",
                price_centavos=10000,
                freight_value_centavos=2000,
            ),
        ],
        payments=[
            PaymentComponent(
                payment_sequential=1,
                payment_type="credit_card",
                payment_installments=1,
                payment_value_centavos=12000,
            ),
        ],
    )

    # Đơn 2: Processing order đủ điều kiện cancel theo POL-05
    order_processing = Order(
        order_id=f"o_proc_{suffix}",
        customer_id=customer.customer_id_mapping,
        order_status="processing",
        order_purchase_timestamp="2018-05-10 10:00:00",
        order_approved_at="2018-05-10 10:15:00",
        order_delivered_carrier_date=None,
        order_delivered_customer_date=None,
        order_estimated_delivery_date="2018-05-25 00:00:00",
        source_type="synthetic",
        is_scenario_override=True,
        dataset_release_id="m1-tests-v1",
        scenario_id=scenario.scenario_id,
        items=[
            OrderItem(
                order_item_id=1,
                product_id="prod_can_1",
                seller_id="seller_1",
                price_centavos=5000,
                freight_value_centavos=1000,
            ),
        ],
        payments=[
            PaymentComponent(
                payment_sequential=1,
                payment_type="credit_card",
                payment_installments=1,
                payment_value_centavos=6000,
            ),
        ],
    )

    db_session.add_all([order_canceled, order_processing])
    await db_session.commit()

    return SimpleNamespace(
        customer=customer,
        approver=approver,
        order_canceled=order_canceled,
        order_processing=order_processing,
        scenario=scenario,
    )


@pytest.mark.anyio
async def test_m1_09_create_refund_request(db_session, seeded_lifecycle):
    quote_service = QuoteService()
    action_service = ActionService()

    # 1. Cấp quote hoàn tiền
    quote = await quote_service.create_quote(
        session=db_session,
        principal=seeded_lifecycle.customer,
        order_id=seeded_lifecycle.order_canceled.order_id,
        payload=QuoteCreateInput(action_type="refund", reason="Đơn đã hủy yêu cầu hoàn tiền"),
    )
    assert quote.action_type == "refund"
    assert quote.amount_centavos == 12000

    # 2. Tạo action request hoàn tiền từ token
    req = await action_service.create_refund_request(
        session=db_session,
        principal=seeded_lifecycle.customer,
        confirmation_token=quote.confirmation_token,
    )

    assert req.request_id.startswith("req_")
    assert req.action_type == "refund"
    assert req.amount_centavos == 12000
    assert req.status == "pending_approval"
    assert req.is_active is True

    # 3. Chặn tạo request thứ 2 khi request 1 đang active -> 409
    q2 = ActionQuote(
        quote_id=f"quote_{uuid.uuid4().hex[:16]}",
        order_id=seeded_lifecycle.order_canceled.order_id,
        principal_id=seeded_lifecycle.customer.principal_id,
        action_type="refund",
        amount_centavos=12000,
        reason="Lý do khác",
        policy_clause_id="POL-07",
        policy_version="DEMO-1",
        quote_hash="dummy_hash",
        confirmation_token=secrets.token_urlsafe(32),
        expires_at_utc=utc_now() + timedelta(minutes=15),
        status="issued",
        created_at_utc=utc_now(),
    )
    db_session.add(q2)
    await db_session.flush()

    with pytest.raises(HTTPException) as exc:
        await action_service.create_refund_request(
            session=db_session,
            principal=seeded_lifecycle.customer,
            confirmation_token=q2.confirmation_token,
        )
    assert exc.value.status_code == 409


@pytest.mark.anyio
async def test_m1_10_withdraw_request(db_session, seeded_lifecycle):
    quote_service = QuoteService()
    action_service = ActionService()

    quote = await quote_service.create_quote(
        session=db_session,
        principal=seeded_lifecycle.customer,
        order_id=seeded_lifecycle.order_processing.order_id,
        payload=QuoteCreateInput(action_type="cancel", reason="Rút đề nghị thử nghiệm"),
    )
    req = await action_service.create_cancel_request(
        session=db_session,
        principal=seeded_lifecycle.customer,
        confirmation_token=quote.confirmation_token,
    )
    assert req.status == "pending_approval"
    assert req.is_active is True

    # Khách hàng rút đề nghị
    withdrawn = await action_service.withdraw_request(
        session=db_session,
        principal=seeded_lifecycle.customer,
        request_id=req.request_id,
    )
    assert withdrawn.status == "withdrawn"
    assert withdrawn.is_active is False

    # Không thể rút lại đề nghị đã kết thúc -> 409
    with pytest.raises(HTTPException) as exc:
        await action_service.withdraw_request(
            session=db_session,
            principal=seeded_lifecycle.customer,
            request_id=req.request_id,
        )
    assert exc.value.status_code == 409


@pytest.mark.anyio
async def test_m1_11_approvals_rbac_and_decision(db_session, seeded_lifecycle):
    quote_service = QuoteService()
    action_service = ActionService()

    # 1. Tạo request chờ duyệt
    quote = await quote_service.create_quote(
        session=db_session,
        principal=seeded_lifecycle.customer,
        order_id=seeded_lifecycle.order_processing.order_id,
        payload=QuoteCreateInput(action_type="cancel", reason="Cần duyệt"),
    )
    req = await action_service.create_cancel_request(
        session=db_session,
        principal=seeded_lifecycle.customer,
        confirmation_token=quote.confirmation_token,
    )

    # 2. Khách hàng xem danh sách duyệt bị từ chối 403
    with pytest.raises(HTTPException) as exc:
        await action_service.list_pending_approvals(
            session=db_session,
            principal=seeded_lifecycle.customer,
        )
    assert exc.value.status_code == 403

    # 3. Người duyệt xem danh sách thành công
    approvals = await action_service.list_pending_approvals(
        session=db_session,
        principal=seeded_lifecycle.approver,
    )
    assert any(r.request_id == req.request_id for r in approvals)

    # 4. Người duyệt quyết định với sai version -> 409
    with pytest.raises(HTTPException) as exc:
        await action_service.submit_approval_decision(
            session=db_session,
            principal=seeded_lifecycle.approver,
            request_id=req.request_id,
            payload=ApprovalDecisionInput(
                decision="approved",
                reason="Đồng ý duyệt",
                request_version=999,
            ),
        )
    assert exc.value.status_code == 409

    # 5. Người duyệt duyệt thành công
    dec = await action_service.submit_approval_decision(
        session=db_session,
        principal=seeded_lifecycle.approver,
        request_id=req.request_id,
        payload=ApprovalDecisionInput(
            decision="approved",
            reason="Hồ sơ hợp lệ",
            request_version=req.version,
        ),
    )
    assert dec.decision == "approved"
    assert dec.approver_id == seeded_lifecycle.approver.principal_id

    await db_session.refresh(req)
    assert req.status == "approved"
    assert req.is_active is True


@pytest.mark.anyio
async def test_m1_12_and_13_simulated_execution(db_session, seeded_lifecycle):
    quote_service = QuoteService()
    action_service = ActionService()

    # 1. Tạo và duyệt đề nghị hủy
    quote = await quote_service.create_quote(
        session=db_session,
        principal=seeded_lifecycle.customer,
        order_id=seeded_lifecycle.order_processing.order_id,
        payload=QuoteCreateInput(action_type="cancel", reason="Hủy để thực thi"),
    )
    req = await action_service.create_cancel_request(
        session=db_session,
        principal=seeded_lifecycle.customer,
        confirmation_token=quote.confirmation_token,
    )
    await action_service.submit_approval_decision(
        session=db_session,
        principal=seeded_lifecycle.approver,
        request_id=req.request_id,
        payload=ApprovalDecisionInput(
            decision="approved",
            reason="Đồng ý thực thi",
            request_version=req.version,
        ),
    )

    # 2. Thực thi mô phỏng lần 1
    exec_key = f"key_{uuid.uuid4().hex}"
    execution = await action_service.execute_approved_request(
        session=db_session,
        principal=seeded_lifecycle.approver,
        request_id=req.request_id,
        payload=ExecuteActionInput(idempotency_key=exec_key),
    )

    assert execution.result_status == "simulated_succeeded"
    assert execution.amount_centavos == 6000

    # Trạng thái đơn đổi sang canceled
    await db_session.refresh(seeded_lifecycle.order_processing)
    assert seeded_lifecycle.order_processing.order_status == "canceled"

    # ActionRequest is_active chuyển thành False
    await db_session.refresh(req)
    assert req.is_active is False

    # Đã có bản ghi AuditEvent
    audit = await db_session.scalar(
        select(AuditEvent).where(AuditEvent.target_id == seeded_lifecycle.order_processing.order_id)
    )
    assert audit is not None
    assert audit.action == "execute_cancel"

    # 3. Gửi lại cùng idempotency_key trả kết quả cũ (Idempotency)
    second_exec = await action_service.execute_approved_request(
        session=db_session,
        principal=seeded_lifecycle.approver,
        request_id=req.request_id,
        payload=ExecuteActionInput(idempotency_key=exec_key),
    )
    assert second_exec.execution_id == execution.execution_id

    # 4. Gửi cùng idempotency_key cho request khác nhận 409
    with pytest.raises(HTTPException) as exc:
        await action_service.execute_approved_request(
            session=db_session,
            principal=seeded_lifecycle.approver,
            request_id="req_other",
            payload=ExecuteActionInput(idempotency_key=exec_key),
        )
    assert exc.value.status_code == 409
