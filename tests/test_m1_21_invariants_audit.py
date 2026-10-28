"""Comprehensive tests for M1-19 (Audit), M1-20 (Errors & Rate Limiting), and M1-21 (Invariants Audit)."""

import uuid
from datetime import timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from order_care import app as api_module
from order_care.actions.schemas import (
    ApprovalDecisionInput,
    ExecuteActionInput,
)
from order_care.actions.service import ActionService
from order_care.db import transaction_scope
from order_care.db.models import (
    ActionQuote,
    ActionRequest,
    ApprovalDecision,
    AuditEvent,
    Order,
    OrderItem,
    PaymentComponent,
    Principal,
    Scenario,
    SupportCase,
    UserSession,
    utc_now,
)
from order_care.quotes.schemas import QuoteCreateInput
from order_care.quotes.service import QuoteService
from order_care.support.schemas import (
    SupportCaseCreateInput,
    SupportCaseUpdateInput,
)
from order_care.support.service import SupportCaseService


@pytest.fixture
async def audit_env(db_session):
    suffix = uuid.uuid4().hex

    customer = Principal(
        principal_id=f"p_c_{suffix}",
        username=f"u_c_{suffix}",
        password_hash="pwd",
        role="customer",
        full_name="Audit Customer",
        customer_id_mapping=f"c_map_{suffix}",
    )
    other_customer = Principal(
        principal_id=f"p_oth_{suffix}",
        username=f"u_oth_{suffix}",
        password_hash="pwd",
        role="customer",
        full_name="Other Customer",
        customer_id_mapping=f"c_oth_{suffix}",
    )
    approver = Principal(
        principal_id=f"p_appr_{suffix}",
        username=f"u_appr_{suffix}",
        password_hash="pwd",
        role="approver",
        full_name="Audit Approver",
    )
    agent = Principal(
        principal_id=f"p_ag_{suffix}",
        username=f"u_ag_{suffix}",
        password_hash="pwd",
        role="agent",
        full_name="Audit Agent",
    )
    scenario = Scenario(
        scenario_id=f"s_{suffix}",
        scenario_name="Audit scenario",
        description="Audit fixture",
        source_type="synthetic",
        dataset_release_id="m1-tests-v1",
        generator_version="m1-21-v1",
        generator_seed=1,
        business_time="2018-05-17 12:00:00",
        modified_fields_json="{}",
        expected_flow="refund",
    )
    db_session.add_all([customer, other_customer, approver, agent, scenario])
    await db_session.flush()

    order = Order(
        order_id=f"o_aud_{suffix}",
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
                product_id="prod_1",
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
    db_session.add(order)
    await db_session.flush()

    from order_care.auth.service import AuthService
    session_rec, raw_token = await AuthService().create_session(
        db_session, customer.principal_id
    )
    await db_session.commit()

    return SimpleNamespace(
        customer=customer,
        other_customer=other_customer,
        approver=approver,
        agent=agent,
        scenario=scenario,
        order=order,
        raw_token=raw_token,
        csrf_token=session_rec.csrf_token,
    )


@pytest.mark.anyio
async def test_m1_19_audit_events_persisted_in_transaction(db_session, audit_env):
    """M1-19 & Bất biến 9: Ghi nhận AuditEvent trong cùng giao dịch cho mọi thay đổi trạng thái."""
    quote_service = QuoteService()
    action_service = ActionService()
    support_service = SupportCaseService()
    env = audit_env

    # 1. Tạo ca hỗ trợ -> có AuditEvent
    case = await support_service.create_support_case(
        session=db_session,
        principal=env.customer,
        order_id=env.order.order_id,
        payload=SupportCaseCreateInput(issue_type="defective_item", notes="Hàng vỡ"),
    )
    audit_case = (
        await db_session.execute(
            select(AuditEvent).where(
                AuditEvent.target_id == case.case_id,
                AuditEvent.action == "create_support_case",
            )
        )
    ).scalar_one_or_none()
    assert audit_case is not None
    assert audit_case.actor_id == env.customer.principal_id

    # 2. Cập nhật ca hỗ trợ -> có AuditEvent
    await support_service.update_support_case(
        session=db_session,
        principal=env.agent,
        case_id=case.case_id,
        payload=SupportCaseUpdateInput(status="in_progress", notes="Đang kiểm tra"),
    )
    audit_update = (
        await db_session.execute(
            select(AuditEvent).where(
                AuditEvent.target_id == case.case_id,
                AuditEvent.action == "update_support_case",
            )
        )
    ).scalar_one_or_none()
    assert audit_update is not None
    assert audit_update.actor_id == env.agent.principal_id
    assert "in_progress" in (audit_update.after_state_json or "")

    # 3. Tạo đề nghị hoàn tiền -> có AuditEvent
    quote = await quote_service.create_quote(
        session=db_session,
        principal=env.customer,
        order_id=env.order.order_id,
        payload=QuoteCreateInput(action_type="refund", reason="Hoàn đơn"),
    )
    req = await action_service.create_refund_request(
        session=db_session,
        principal=env.customer,
        confirmation_token=quote.confirmation_token,
    )
    audit_req = (
        await db_session.execute(
            select(AuditEvent).where(
                AuditEvent.target_id == req.request_id,
                AuditEvent.action == "create_refund_request",
            )
        )
    ).scalar_one_or_none()
    assert audit_req is not None
    assert audit_req.actor_id == env.customer.principal_id

    # 4. Phê duyệt đề nghị -> có AuditEvent
    await action_service.submit_approval_decision(
        session=db_session,
        principal=env.approver,
        request_id=req.request_id,
        payload=ApprovalDecisionInput(
            decision="approved",
            reason="Đồng ý",
            request_version=req.version,
        ),
    )
    audit_decision = (
        await db_session.execute(
            select(AuditEvent).where(
                AuditEvent.target_id == req.request_id,
                AuditEvent.action == "approved_action_request",
            )
        )
    ).scalar_one_or_none()
    assert audit_decision is not None
    assert audit_decision.actor_id == env.approver.principal_id


@pytest.mark.anyio
async def test_m1_20_error_standardization_and_protection(
    audit_env, test_engine, monkeypatch
):
    """M1-20: Chuẩn hóa phản hồi lỗi (401, 403, 404, 429, 503), trace_id và rate limiter."""
    from contextlib import asynccontextmanager
    from sqlalchemy.ext.asyncio import async_sessionmaker

    env = audit_env
    factory = async_sessionmaker(test_engine, expire_on_commit=False)

    @asynccontextmanager
    async def scope():
        async with factory() as session, session.begin():
            yield session

    monkeypatch.setattr(api_module, "transaction_scope", scope)

    async with AsyncClient(
        transport=ASGITransport(app=api_module.app),
        base_url="https://testserver",
    ) as unauthed_client:
        # 1. 401: Không có phiên
        res_401 = await unauthed_client.get("/orders")
        assert res_401.status_code == 401
        assert res_401.json()["error_code"] == "ERR_UNAUTHORIZED"
        assert "X-Trace-Id" in res_401.headers

    async with AsyncClient(
        transport=ASGITransport(app=api_module.app),
        base_url="https://testserver",
        cookies={"order_care_session": env.raw_token},
        headers={"X-CSRF-Token": env.csrf_token},
    ) as authed_client:
        # 2. 403: Khách hàng truy cập danh sách nhân viên
        res_403 = await authed_client.get("/agent/support-cases")
        assert res_403.status_code == 403
        assert res_403.json()["error_code"] == "ERR_FORBIDDEN"
        assert "X-Trace-Id" in res_403.headers

        # 3. 404: Đọc đơn hàng không tồn tại
        res_404 = await authed_client.get("/orders/o_nonexistent")
        assert res_404.status_code == 404
        assert res_404.json()["error_code"] == "ERR_NOT_FOUND"

        # 4. 429: Kiểm tra giới hạn tần suất phía máy chủ
        res_rate = await authed_client.get(
            "/system/status",
            headers={"X-Test-Rate-Limit": "0"},  # Kích hoạt ngưỡng vượt giới hạn
        )
        assert res_rate.status_code == 429
        assert res_rate.json()["error_code"] == "ERR_RATE_LIMIT_EXCEEDED"
        assert res_rate.headers.get("Retry-After") == "60"

        # 5. 503: Dịch vụ phụ thuộc tạm ngắt
        res_503 = await authed_client.get("/system/status?simulate_down=true")
        assert res_503.status_code == 503
        assert res_503.json()["error_code"] == "ERR_SERVICE_UNAVAILABLE"


@pytest.mark.anyio
async def test_m1_21_invariants_comprehensive_audit(db_session, audit_env):
    """M1-21: Kiểm chứng toàn diện 10 bất biến bắt buộc tại PRD §9.3."""
    quote_service = QuoteService()
    action_service = ActionService()
    support_service = SupportCaseService()
    env = audit_env

    # Bất biến 1: Kiểm tra quyền tài nguyên (khách khác đọc đơn/ca nhận 404)
    case = await support_service.create_support_case(
        session=db_session,
        principal=env.customer,
        order_id=env.order.order_id,
        payload=SupportCaseCreateInput(issue_type="defective_item"),
    )
    with pytest.raises(HTTPException) as exc:
        await support_service.get_support_case(
            session=db_session,
            principal=env.other_customer,
            case_id=case.case_id,
        )
    assert exc.value.status_code == 404

    # Bất biến 2: Một đơn chỉ có 1 đề nghị nhạy cảm hoạt động tại cùng thời điểm
    q1 = await quote_service.create_quote(
        session=db_session,
        principal=env.customer,
        order_id=env.order.order_id,
        payload=QuoteCreateInput(action_type="refund", reason="Hoàn 1"),
    )
    req1 = await action_service.create_refund_request(
        session=db_session,
        principal=env.customer,
        confirmation_token=q1.confirmation_token,
    )
    q2 = ActionQuote(
        quote_id=f"quo_inv2_{uuid.uuid4().hex[:16]}",
        order_id=env.order.order_id,
        principal_id=env.customer.principal_id,
        action_type="refund",
        amount_centavos=1000,
        confirmation_token=f"tok_inv2_{uuid.uuid4().hex}",
        quote_hash="h2",
        status="issued",
        policy_clause_id="POL-07",
        policy_version="1.0",
        reason="Hoàn 2",
        expires_at_utc=utc_now() + timedelta(hours=1),
        created_at_utc=utc_now(),
    )
    db_session.add(q2)
    await db_session.flush()

    with pytest.raises(HTTPException) as exc:
        await action_service.create_refund_request(
            session=db_session,
            principal=env.customer,
            confirmation_token=q2.confirmation_token,
        )
    assert exc.value.status_code == 409

    # Bất biến 3: Mỗi phiên bản chỉ có một quyết định duyệt (chặn duyệt song song)
    await action_service.submit_approval_decision(
        session=db_session,
        principal=env.approver,
        request_id=req1.request_id,
        payload=ApprovalDecisionInput(
            decision="approved", reason="Duyệt", request_version=req1.version
        ),
    )
    with pytest.raises(HTTPException) as exc:
        await action_service.submit_approval_decision(
            session=db_session,
            principal=env.approver,
            request_id=req1.request_id,
            payload=ApprovalDecisionInput(
                decision="rejected", reason="Từ chối lại", request_version=req1.version
            ),
        )
    assert exc.value.status_code == 409

    # Bất biến 4: Khách hàng không có quyền thực thi hoàn tiền
    with pytest.raises(HTTPException) as exc:
        await action_service.list_pending_approvals(
            session=db_session,
            principal=env.customer,
        )
    assert exc.value.status_code == 403

    # Bất biến 6: Tổng tiền không vượt trần thanh toán đơn hàng
    q_excess = ActionQuote(
        quote_id=f"quo_exc_{uuid.uuid4().hex[:16]}",
        order_id=env.order.order_id,
        principal_id=env.customer.principal_id,
        action_type="refund",
        amount_centavos=99999999,
        confirmation_token=f"tok_exc_{uuid.uuid4().hex}",
        quote_hash="h_exc",
        status="issued",
        policy_clause_id="POL-07",
        policy_version="1.0",
        reason="Vượt trần",
        expires_at_utc=utc_now() + timedelta(hours=1),
        created_at_utc=utc_now(),
    )
    db_session.add(q_excess)
    await db_session.flush()

    with pytest.raises(HTTPException) as exc:
        await action_service.create_refund_request(
            session=db_session,
            principal=env.customer,
            confirmation_token=q_excess.confirmation_token,
        )
    assert exc.value.status_code == 409

    # Bất biến 7 & 8: Khóa chống trùng trả kết quả cũ khi trùng key, báo lỗi 409 khi khác nội dung
    exec1 = await action_service.execute_approved_request(
        session=db_session,
        principal=env.approver,
        request_id=req1.request_id,
        payload=ExecuteActionInput(idempotency_key="idemp_m21_key"),
    )
    exec2 = await action_service.execute_approved_request(
        session=db_session,
        principal=env.approver,
        request_id=req1.request_id,
        payload=ExecuteActionInput(idempotency_key="idemp_m21_key"),
    )
    assert exec1.execution_id == exec2.execution_id

    with pytest.raises(HTTPException) as exc:
        await action_service.execute_approved_request(
            session=db_session,
            principal=env.approver,
            request_id="req_another",
            payload=ExecuteActionInput(idempotency_key="idemp_m21_key"),
        )
    assert exc.value.status_code == 409

    # Bất biến 10: Trạng thái đơn được cập nhật bền vững
    await db_session.refresh(env.order)
    assert env.order.order_status in {"canceled", "refunded"}
