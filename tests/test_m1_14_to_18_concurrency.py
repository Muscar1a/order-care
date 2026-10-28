"""Tests for concurrency, financial ceiling, idempotency, retry/recovery, and agent escalation — PRD §9, FR-14 to FR-17, M1-14 to M1-18."""

import hashlib
import uuid
from datetime import timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from order_care.actions.schemas import (
    ApprovalDecisionInput,
    ExecuteActionInput,
)
from order_care.actions.service import ActionService
from order_care.db.models import (
    ActionQuote,
    ActionRequest,
    AuditEvent,
    IdempotencyRecord,
    Order,
    OrderItem,
    PaymentComponent,
    Principal,
    Scenario,
    SimulatedExecution,
    SupportCase,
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
async def seeded_concurrency_env(db_session):
    suffix = uuid.uuid4().hex

    customer = Principal(
        principal_id=f"p_cust_{suffix}",
        username=f"u_cust_{suffix}",
        password_hash="unused",
        role="customer",
        full_name="Concurrency Customer",
        customer_id_mapping=f"c_{suffix}",
    )

    other_customer = Principal(
        principal_id=f"p_other_{suffix}",
        username=f"u_other_{suffix}",
        password_hash="unused",
        role="customer",
        full_name="Other Customer",
        customer_id_mapping=f"c_oth_{suffix}",
    )

    approver = Principal(
        principal_id=f"p_appr_{suffix}",
        username=f"u_appr_{suffix}",
        password_hash="unused",
        role="approver",
        full_name="Concurrency Approver",
    )

    agent = Principal(
        principal_id=f"p_agent_{suffix}",
        username=f"u_agent_{suffix}",
        password_hash="unused",
        role="agent",
        full_name="Support Agent",
    )

    ops = Principal(
        principal_id=f"p_ops_{suffix}",
        username=f"u_ops_{suffix}",
        password_hash="unused",
        role="ops",
        full_name="Ops Lead",
    )

    scenario = Scenario(
        scenario_id=f"s_{suffix}",
        scenario_name="Concurrency fixture",
        description="Synthetic concurrency test data",
        source_type="synthetic",
        dataset_release_id="m1-tests-v1",
        generator_version="m1-14-v1",
        generator_seed=1,
        business_time="2018-05-17 12:00:00",
        modified_fields_json="{}",
        expected_flow="refund",
    )

    db_session.add_all([customer, other_customer, approver, agent, ops, scenario])
    await db_session.flush()

    # Đơn hàng canceled có thanh toán 10000 centavos
    order = Order(
        order_id=f"o_conc_{suffix}",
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
                product_id="prod_conc_1",
                seller_id="seller_1",
                price_centavos=8000,
                freight_value_centavos=2000,
            ),
        ],
        payments=[
            PaymentComponent(
                payment_sequential=1,
                payment_type="credit_card",
                payment_installments=1,
                payment_value_centavos=10000,
            ),
        ],
    )
    db_session.add(order)
    await db_session.flush()

    return SimpleNamespace(
        customer=customer,
        other_customer=other_customer,
        approver=approver,
        agent=agent,
        ops=ops,
        scenario=scenario,
        order=order,
    )


@pytest.mark.anyio
async def test_m1_14_financial_ceiling_and_active_request_conflict(
    db_session, seeded_concurrency_env
):
    """M1-14: Chặn đồng thời 2 yêu cầu nhạy cảm trên một đơn và chặn vượt trần tài chính."""
    quote_service = QuoteService()
    action_service = ActionService()
    env = seeded_concurrency_env

    # 1. Tạo quote hoàn tiền 6,000 centavos (hợp lệ <= 10,000)
    q1 = await quote_service.create_quote(
        session=db_session,
        principal=env.customer,
        order_id=env.order.order_id,
        payload=QuoteCreateInput(action_type="refund", reason="Hoàn lần 1"),
    )
    assert q1.amount_centavos == 10000  # full refund theo quote

    # Giả sử ta điều chỉnh q1.amount_centavos = 6000 cho kịch bản hoàn từng phần
    q1.amount_centavos = 6000
    await db_session.flush()

    req1 = await action_service.create_refund_request(
        session=db_session,
        principal=env.customer,
        confirmation_token=q1.confirmation_token,
    )
    assert req1.is_active is True

    # 2. Tạo tiếp đề nghị thứ hai khi đề nghị 1 đang active -> bị chặn 409
    # Cần tạo quote mới trước
    q2 = ActionQuote(
        quote_id=f"quo_{uuid.uuid4().hex[:16]}",
        order_id=env.order.order_id,
        principal_id=env.customer.principal_id,
        action_type="refund",
        amount_centavos=3000,
        confirmation_token=f"tok_{uuid.uuid4().hex}",
        quote_hash="hash2",
        status="issued",
        policy_clause_id="POL-07",
        policy_version="1.0",
        reason="Hoàn lần 2",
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
    assert "chờ xử lý" in exc.value.detail or "hoạt động" in exc.value.detail

    # 3. Phê duyệt và thực thi req1 thành công (đã hoàn 6,000 centavos)
    await action_service.submit_approval_decision(
        session=db_session,
        principal=env.approver,
        request_id=req1.request_id,
        payload=ApprovalDecisionInput(
            decision="approved",
            reason="Duyệt hoàn 1",
            request_version=req1.version,
        ),
    )
    await action_service.execute_approved_request(
        session=db_session,
        principal=env.approver,
        request_id=req1.request_id,
        payload=ExecuteActionInput(idempotency_key="idemp_req1_exec"),
    )
    await db_session.refresh(req1)
    assert req1.is_active is False

    # 4. Tạo tiếp quote thứ 3 với số tiền 5,000 centavos (6,000 + 5,000 = 11,000 > 10,000)
    q3 = ActionQuote(
        quote_id=f"quo_{uuid.uuid4().hex[:16]}",
        order_id=env.order.order_id,
        principal_id=env.customer.principal_id,
        action_type="refund",
        amount_centavos=5000,
        confirmation_token=f"tok_{uuid.uuid4().hex}",
        quote_hash="hash3",
        status="issued",
        policy_clause_id="POL-07",
        policy_version="1.0",
        reason="Hoàn vượt trần",
        expires_at_utc=utc_now() + timedelta(hours=1),
        created_at_utc=utc_now(),
    )
    db_session.add(q3)
    await db_session.flush()

    with pytest.raises(HTTPException) as exc:
        await action_service.create_refund_request(
            session=db_session,
            principal=env.customer,
            confirmation_token=q3.confirmation_token,
        )
    assert exc.value.status_code == 409
    assert "vượt quá số tiền thanh toán" in exc.value.detail


@pytest.mark.anyio
async def test_m1_15_database_idempotency(db_session, seeded_concurrency_env):
    """M1-15: Chống trùng ở cơ sở dữ liệu qua IdempotencyRecord."""
    quote_service = QuoteService()
    action_service = ActionService()
    env = seeded_concurrency_env

    # Chuẩn bị yêu cầu đã được duyệt
    q = await quote_service.create_quote(
        session=db_session,
        principal=env.customer,
        order_id=env.order.order_id,
        payload=QuoteCreateInput(action_type="refund", reason="Hoàn kiểm tra idemp"),
    )
    req = await action_service.create_refund_request(
        session=db_session,
        principal=env.customer,
        confirmation_token=q.confirmation_token,
    )
    await action_service.submit_approval_decision(
        session=db_session,
        principal=env.approver,
        request_id=req.request_id,
        payload=ApprovalDecisionInput(
            decision="approved",
            reason="Duyệt idemp",
            request_version=req.version,
        ),
    )

    # 1. Thực thi lần đầu với key1
    exec1 = await action_service.execute_approved_request(
        session=db_session,
        principal=env.approver,
        request_id=req.request_id,
        payload=ExecuteActionInput(idempotency_key="key_idemp_15"),
    )
    assert exec1.result_status == "simulated_succeeded"

    # Kiểm tra IdempotencyRecord được ghi nhận trong DB
    idemp_stmt = select(IdempotencyRecord).where(
        IdempotencyRecord.idempotency_key == "key_idemp_15",
        IdempotencyRecord.scope == "executions",
    )
    record = (await db_session.execute(idemp_stmt)).scalar_one_or_none()
    assert record is not None
    assert record.response_status_code == 200

    # 2. Gọi lại với cùng key và cùng nội dung -> trả về kết quả đã lưu mà không tạo lại
    exec2 = await action_service.execute_approved_request(
        session=db_session,
        principal=env.approver,
        request_id=req.request_id,
        payload=ExecuteActionInput(idempotency_key="key_idemp_15"),
    )
    assert exec2.execution_id == exec1.execution_id

    # 3. Dùng cùng key nhưng khác request_id -> phát hiện xung đột và trả 409
    with pytest.raises(HTTPException) as exc:
        await action_service.execute_approved_request(
            session=db_session,
            principal=env.approver,
            request_id="req_another_request_id",
            payload=ExecuteActionInput(idempotency_key="key_idemp_15"),
        )
    assert exc.value.status_code == 409
    assert "nội dung yêu cầu khác" in exc.value.detail


@pytest.mark.anyio
async def test_m1_16_retry_and_recovery_lease(db_session, seeded_concurrency_env):
    """M1-16: Quản lý Lease, thử lại tối đa 2 lần và chuyển failed_final khi vượt quá hạn mức."""
    quote_service = QuoteService()
    action_service = ActionService()
    env = seeded_concurrency_env

    q = await quote_service.create_quote(
        session=db_session,
        principal=env.customer,
        order_id=env.order.order_id,
        payload=QuoteCreateInput(action_type="refund", reason="Thử lại và lease"),
    )
    # Giới hạn số tiền q là 4000 centavos để đơn vẫn còn trần tài chính cho req2
    q.amount_centavos = 4000
    await db_session.flush()

    req = await action_service.create_refund_request(
        session=db_session,
        principal=env.customer,
        confirmation_token=q.confirmation_token,
    )
    await action_service.submit_approval_decision(
        session=db_session,
        principal=env.approver,
        request_id=req.request_id,
        payload=ApprovalDecisionInput(
            decision="approved",
            reason="Duyệt thử lại",
            request_version=req.version,
        ),
    )

    now = utc_now()
    # 1. Giả lập một execution đang in_progress với lease chưa hết hạn bởi tiến trình khác
    active_lease_exec = SimulatedExecution(
        execution_id=f"exec_{uuid.uuid4().hex[:16]}",
        request_id=req.request_id,
        idempotency_key="lease_test_key",
        lease_owner="worker_process_a",
        lease_expires_at_utc=now + timedelta(minutes=4),
        retry_count=0,
        result_status="in_progress",
        amount_centavos=req.amount_centavos,
        executed_at_utc=now,
    )
    db_session.add(active_lease_exec)
    await db_session.flush()

    # Thử thực thi khi lease còn hiệu lực -> 409
    with pytest.raises(HTTPException) as exc:
        await action_service.execute_approved_request(
            session=db_session,
            principal=env.approver,
            request_id=req.request_id,
            payload=ExecuteActionInput(idempotency_key="new_key_while_locked"),
        )
    assert exc.value.status_code == 409
    assert "Một tiến trình khác đang thực thi" in exc.value.detail

    # 2. Giả lập lease đã hết hạn trong quá khứ -> cho phép worker khác nhận lại lease và tăng retry_count
    active_lease_exec.lease_expires_at_utc = now - timedelta(minutes=1)
    active_lease_exec.retry_count = 1
    await db_session.flush()

    # Thực thi thành công khi lease hết hạn
    completed = await action_service.execute_approved_request(
        session=db_session,
        principal=env.approver,
        request_id=req.request_id,
        payload=ExecuteActionInput(idempotency_key="recovery_key"),
    )
    assert completed.result_status == "simulated_succeeded"
    assert completed.lease_owner is None
    assert completed.lease_expires_at_utc is None

    # 3. Khi retry_count >= 2 và vẫn chưa thành công -> chuyển sang failed_final và needs_reconfirmation
    q_retry = ActionQuote(
        quote_id=f"quo_{uuid.uuid4().hex[:16]}",
        order_id=env.order.order_id,
        principal_id=env.customer.principal_id,
        action_type="refund",
        amount_centavos=1000,
        confirmation_token=f"tok_{uuid.uuid4().hex}",
        quote_hash="hash_retry_exceeded",
        status="confirmed",
        policy_clause_id="POL-07",
        policy_version="1.0",
        reason="Thử lại vượt mức",
        expires_at_utc=now + timedelta(hours=24),
        created_at_utc=now,
    )
    db_session.add(q_retry)
    await db_session.flush()

    req2 = ActionRequest(
        request_id=f"req_{uuid.uuid4().hex[:16]}",
        order_id=env.order.order_id,
        principal_id=env.customer.principal_id,
        dataset_release_id="m1-tests-v1",
        scenario_id=env.scenario.scenario_id,
        action_type="refund",
        amount_centavos=1000,
        reason="Thử lại vượt mức",
        policy_clause_id="POL-07",
        policy_version="1.0",
        quote_id=q_retry.quote_id,
        status="approved",
        version=1,
        is_active=True,
        approval_expires_at_utc=now + timedelta(hours=24),
        created_at_utc=now,
        updated_at_utc=now,
    )
    db_session.add(req2)
    await db_session.flush()

    failed_exec = SimulatedExecution(
        execution_id=f"exec_{uuid.uuid4().hex[:16]}",
        request_id=req2.request_id,
        idempotency_key="key_retry_exceeded",
        lease_owner="worker_stalled",
        lease_expires_at_utc=now - timedelta(minutes=1),
        retry_count=2,  # Đã thử 2 lần
        result_status="in_progress",
        amount_centavos=1000,
        executed_at_utc=now,
    )
    db_session.add(failed_exec)
    await db_session.flush()

    with pytest.raises(HTTPException) as exc:
        await action_service.execute_approved_request(
            session=db_session,
            principal=env.approver,
            request_id=req2.request_id,
            payload=ExecuteActionInput(idempotency_key="key_attempt_3"),
        )
    assert exc.value.status_code == 409
    assert "Vượt quá 2 lần thử lại tự động" in exc.value.detail

    await db_session.refresh(failed_exec)
    await db_session.refresh(req2)
    assert failed_exec.result_status == "failed_final"
    assert req2.status == "needs_reconfirmation"
    assert req2.is_active is False


@pytest.mark.anyio
async def test_m1_17_read_case_status_and_results(db_session, seeded_concurrency_env):
    """M1-17: Đọc trạng thái ca và kết quả, phân biệt trạng thái duyệt với thực thi."""
    quote_service = QuoteService()
    action_service = ActionService()
    env = seeded_concurrency_env

    q = await quote_service.create_quote(
        session=db_session,
        principal=env.customer,
        order_id=env.order.order_id,
        payload=QuoteCreateInput(action_type="refund", reason="Kiểm tra trạng thái ca"),
    )
    req = await action_service.create_refund_request(
        session=db_session,
        principal=env.customer,
        confirmation_token=q.confirmation_token,
    )

    # 1. Khách hàng khác đọc request -> 404 (bảo mật dữ liệu)
    with pytest.raises(HTTPException) as exc:
        await action_service.get_action_request(
            session=db_session,
            principal=env.other_customer,
            request_id=req.request_id,
        )
    assert exc.value.status_code == 404

    # 2. Chủ sở hữu đọc khi chưa duyệt: status=pending_approval, execution_status=not_started
    read_req = await action_service.get_action_request(
        session=db_session,
        principal=env.customer,
        request_id=req.request_id,
    )
    assert read_req.status == "pending_approval"
    assert read_req.execution_status == "not_started"

    # 3. Sau khi duyệt nhưng chưa thực thi: status=approved, execution_status=not_started
    await action_service.submit_approval_decision(
        session=db_session,
        principal=env.approver,
        request_id=req.request_id,
        payload=ApprovalDecisionInput(
            decision="approved",
            reason="Duyệt kiểm tra đọc",
            request_version=req.version,
        ),
    )
    read_req2 = await action_service.get_action_request(
        session=db_session,
        principal=env.customer,
        request_id=req.request_id,
    )
    assert read_req2.status == "approved"
    assert read_req2.execution_status == "not_started"

    # 4. Sau khi thực thi thành công: status=approved, execution_status=simulated_succeeded
    await action_service.execute_approved_request(
        session=db_session,
        principal=env.approver,
        request_id=req.request_id,
        payload=ExecuteActionInput(idempotency_key="key_exec_m17"),
    )
    read_req3 = await action_service.get_action_request(
        session=db_session,
        principal=env.customer,
        request_id=req.request_id,
    )
    assert read_req3.status == "approved"
    assert read_req3.execution_status == "simulated_succeeded"


@pytest.mark.anyio
async def test_m1_18_support_case_escalation_and_management(
    db_session, seeded_concurrency_env
):
    """M1-18: Chuyển nhân viên và quản lý ca hỗ trợ (FR-17)."""
    support_service = SupportCaseService()
    env = seeded_concurrency_env

    # 1. Tạo ca hỗ trợ từ khách hàng
    case = await support_service.create_support_case(
        session=db_session,
        principal=env.customer,
        order_id=env.order.order_id,
        payload=SupportCaseCreateInput(
            issue_type="defective_item",
            notes="Sản phẩm bị vỡ mặt kính khi nhận.",
        ),
    )
    assert case.status == "open"
    assert case.issue_type == "defective_item"

    # 2. Khách hàng không có quyền truy cập danh sách quản lý nhân viên (403)
    with pytest.raises(HTTPException) as exc:
        await support_service.list_agent_cases(
            session=db_session,
            principal=env.customer,
        )
    assert exc.value.status_code == 403

    # 3. Nhân viên / Ops có quyền xem danh sách và lọc theo trạng thái
    cases = await support_service.list_agent_cases(
        session=db_session,
        principal=env.agent,
        status="open",
    )
    assert any(c.case_id == case.case_id for c in cases)

    # 4. Khách hàng không có quyền cập nhật trạng thái ca (403)
    with pytest.raises(HTTPException) as exc:
        await support_service.update_support_case(
            session=db_session,
            principal=env.customer,
            case_id=case.case_id,
            payload=SupportCaseUpdateInput(
                status="in_progress",
                notes="Khách tự cập nhật",
            ),
        )
    assert exc.value.status_code == 403

    # 5. Nhân viên tiếp nhận ca (chuyển sang in_progress) và thêm ghi chú có dấu thời gian
    updated_case = await support_service.update_support_case(
        session=db_session,
        principal=env.agent,
        case_id=case.case_id,
        payload=SupportCaseUpdateInput(
            status="in_progress",
            notes="Đã liên hệ người bán yêu cầu cung cấp hình ảnh đóng gói.",
        ),
    )
    assert updated_case.status == "in_progress"
    assert env.agent.principal_id in updated_case.notes
    assert "Đã liên hệ người bán" in updated_case.notes

    # 6. Quản trị viên (ops) giải quyết ca (chuyển sang resolved) và thêm ghi chú kết luận
    resolved_case = await support_service.update_support_case(
        session=db_session,
        principal=env.ops,
        case_id=case.case_id,
        payload=SupportCaseUpdateInput(
            status="resolved",
            notes="Người bán đồng ý đổi mới linh kiện cho khách hàng.",
        ),
    )
    assert resolved_case.status == "resolved"
    assert env.ops.principal_id in resolved_case.notes
    assert "Người bán đồng ý đổi mới" in resolved_case.notes
