"""Kiểm thử cấu trúc dữ liệu, khóa ngoại, ràng buộc và giao dịch — M1-01."""

import asyncio
from datetime import datetime, timedelta, timezone
import sys
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from order_care.db.config import db_settings
from order_care.db.models import (
    ActionQuote,
    ActionRequest,
    ApprovalDecision,
    AuditEvent,
    Base,
    IdempotencyRecord,
    Order,
    OrderItem,
    PaymentComponent,
    Principal,
    SupportCase,
)

TEST_DB_URL = db_settings.test_database_url


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="session")
async def test_engine():
    engine = create_async_engine(TEST_DB_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(test_engine) -> AsyncSession:
    session_factory = async_sessionmaker(bind=test_engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
        await session.rollback()


def uid(prefix: str = "id") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


async def create_base_order(session: AsyncSession, order_id: str | None = None, customer_id: str | None = None):
    now_utc = datetime.now(timezone.utc)
    p_id = customer_id or uid("cust")
    o_id = order_id or uid("ord")

    principal = Principal(
        principal_id=p_id,
        username=f"user_{p_id}",
        password_hash="argon2_dummy_hash",
        role="customer",
        full_name=f"Customer {p_id}",
        customer_id_mapping=p_id,
    )
    order = Order(
        order_id=o_id,
        customer_id=p_id,
        order_status="processing",
        order_purchase_timestamp="2018-05-01 10:00:00",
        order_estimated_delivery_date="2018-05-15 00:00:00",
    )
    quote = ActionQuote(
        quote_id=uid("quote"),
        order_id=o_id,
        principal_id=p_id,
        action_type="cancel",
        amount_centavos=10000,
        reason="Khách yêu cầu hủy đơn",
        policy_clause_id="CANC-01",
        policy_version="DEMO-1",
        quote_hash="dummy_hash_123",
        confirmation_token=uid("token"),
        expires_at_utc=now_utc + timedelta(minutes=15),
    )
    session.add_all([principal, order, quote])
    await session.commit()
    return principal, order, quote


@pytest.mark.anyio
async def test_tables_created(db_session: AsyncSession):
    """Kiểm tra có thể truy vấn các bảng chính sau khi tạo bảng."""
    result = await db_session.execute(select(Principal))
    assert isinstance(result.scalars().all(), list)


@pytest.mark.anyio
async def test_order_and_items_foreign_key(db_session: AsyncSession):
    """Kiểm tra ràng buộc khóa ngoại order_items trỏ về orders."""
    bad_item = OrderItem(
        order_id="non_existent_order_id",
        order_item_id=1,
        product_id="prod_1",
        seller_id="sell_1",
        price_centavos=5000,
        freight_value_centavos=1000,
    )
    db_session.add(bad_item)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


@pytest.mark.anyio
async def test_invariant_2_single_active_request_per_order(db_session: AsyncSession):
    """Bất biến 2: Chỉ một đề nghị nhạy cảm đang hoạt động trên một đơn."""
    now_utc = datetime.now(timezone.utc)
    principal, order, quote = await create_base_order(db_session)

    # Đề nghị thứ nhất đang active
    req1 = ActionRequest(
        request_id=uid("req"),
        order_id=order.order_id,
        principal_id=principal.principal_id,
        action_type="cancel",
        amount_centavos=10000,
        reason="Lý do hủy 1",
        policy_clause_id="CANC-01",
        policy_version="DEMO-1",
        quote_id=quote.quote_id,
        status="pending_approval",
        version=1,
        is_active=True,
        approval_expires_at_utc=now_utc + timedelta(hours=24),
    )
    db_session.add(req1)
    await db_session.commit()

    # Thử tạo đề nghị thứ hai cũng active trên cùng order_id -> Phải vi phạm uq_active_action_request_per_order
    req2 = ActionRequest(
        request_id=uid("req"),
        order_id=order.order_id,
        principal_id=principal.principal_id,
        action_type="refund",
        amount_centavos=10000,
        reason="Lý do hoàn tiền cạnh tranh",
        policy_clause_id="REF-01",
        policy_version="DEMO-1",
        quote_id=quote.quote_id,
        status="pending_approval",
        version=1,
        is_active=True,
        approval_expires_at_utc=now_utc + timedelta(hours=24),
    )
    async with db_session.begin_nested():
        db_session.add(req2)
        with pytest.raises(IntegrityError):
            await db_session.flush()

    # Sau khi vô hiệu hóa req1 (chuyển terminal state), được phép tạo đề nghị active mới
    req1.is_active = False
    req1.status = "rejected"
    await db_session.commit()

    req3 = ActionRequest(
        request_id=uid("req"),
        order_id=order.order_id,
        principal_id=principal.principal_id,
        action_type="refund",
        amount_centavos=10000,
        reason="Lý do hoàn tiền sau khi hủy bị từ chối",
        policy_clause_id="REF-01",
        policy_version="DEMO-1",
        quote_id=quote.quote_id,
        status="pending_approval",
        version=1,
        is_active=True,
        approval_expires_at_utc=now_utc + timedelta(hours=24),
    )
    db_session.add(req3)
    await db_session.commit()
    assert req3.is_active is True


@pytest.mark.anyio
async def test_invariant_3_single_approval_decision_per_version(db_session: AsyncSession):
    """Bất biến 3: Mỗi phiên bản đề nghị chỉ có một quyết định duyệt có hiệu lực."""
    now_utc = datetime.now(timezone.utc)
    principal, order, quote = await create_base_order(db_session)

    approver = Principal(
        principal_id=uid("appr"),
        username=uid("user_appr"),
        password_hash="dummy_hash",
        role="approver",
        full_name="Approver Officer",
    )
    db_session.add(approver)
    await db_session.commit()

    req = ActionRequest(
        request_id=uid("req"),
        order_id=order.order_id,
        principal_id=principal.principal_id,
        action_type="cancel",
        amount_centavos=10000,
        reason="Chờ duyệt",
        policy_clause_id="CANC-01",
        policy_version="DEMO-1",
        quote_id=quote.quote_id,
        status="pending_approval",
        version=1,
        is_active=True,
        approval_expires_at_utc=now_utc + timedelta(hours=24),
    )
    db_session.add(req)
    await db_session.commit()

    dec1 = ApprovalDecision(
        decision_id=uid("dec"),
        request_id=req.request_id,
        request_version=1,
        approver_id=approver.principal_id,
        decision="approved",
        reason="Hồ sơ hợp lệ",
        decided_at_utc=now_utc,
    )
    db_session.add(dec1)
    await db_session.commit()

    # Quyết định thứ 2 cùng request_id và version=1 phải bị chặn do uq_decision_per_request_version
    dec2 = ApprovalDecision(
        decision_id=uid("dec"),
        request_id=req.request_id,
        request_version=1,
        approver_id=approver.principal_id,
        decision="rejected",
        reason="Quyết định trùng lặp",
        decided_at_utc=now_utc,
    )
    async with db_session.begin_nested():
        db_session.add(dec2)
        with pytest.raises(IntegrityError):
            await db_session.flush()

    # Phiên bản mới (version=2) được phép có quyết định mới
    dec3 = ApprovalDecision(
        decision_id=uid("dec"),
        request_id=req.request_id,
        request_version=2,
        approver_id=approver.principal_id,
        decision="rejected",
        reason="Từ chối phiên bản 2",
        decided_at_utc=now_utc,
    )
    db_session.add(dec3)
    await db_session.commit()


@pytest.mark.anyio
async def test_support_case_single_open_per_order_issue(db_session: AsyncSession):
    """FR-09: Chỉ một ca mở cho cùng đơn và cùng loại vấn đề."""
    principal, order, _ = await create_base_order(db_session)

    case1 = SupportCase(
        case_id=uid("case"),
        order_id=order.order_id,
        principal_id=principal.principal_id,
        issue_type="late_delivery",
        source="customer_chat",
        status="open",
        notes="Giao trễ lần 1",
    )
    db_session.add(case1)
    await db_session.commit()

    # Ca 2 cùng order_id và issue_type='late_delivery' khi ca 1 còn open phải bị IntegrityError
    case2 = SupportCase(
        case_id=uid("case"),
        order_id=order.order_id,
        principal_id=principal.principal_id,
        issue_type="late_delivery",
        source="customer_chat",
        status="in_progress",
        notes="Giao trễ lần 2 khi ca 1 chưa đóng",
    )
    async with db_session.begin_nested():
        db_session.add(case2)
        with pytest.raises(IntegrityError):
            await db_session.flush()

    # Đóng ca 1 -> được phép mở ca mới cho cùng issue_type
    case1.status = "resolved"
    await db_session.commit()

    case3 = SupportCase(
        case_id=uid("case"),
        order_id=order.order_id,
        principal_id=principal.principal_id,
        issue_type="late_delivery",
        source="customer_chat",
        status="open",
        notes="Mở lại sau khi ca trước đã giải quyết",
    )
    db_session.add(case3)
    await db_session.commit()
    assert case3.status == "open"


@pytest.mark.anyio
async def test_idempotency_unique_constraint(db_session: AsyncSession):
    """FR-15, Bất biến 7 & 8: Khóa chống trùng duy nhất theo (principal_id, scope, idempotency_key)."""
    principal, _, _ = await create_base_order(db_session)

    rec1 = IdempotencyRecord(
        record_id=uid("idem"),
        principal_id=principal.principal_id,
        scope="messages",
        idempotency_key="key_12345",
        request_payload_hash="hash_payload_1",
        response_status_code=200,
        response_body_json='{"status": "ok"}',
    )
    db_session.add(rec1)
    await db_session.commit()

    # Cùng principal, scope, idempotency_key phải vi phạm uq_idempotency_scope_key
    rec2 = IdempotencyRecord(
        record_id=uid("idem"),
        principal_id=principal.principal_id,
        scope="messages",
        idempotency_key="key_12345",
        request_payload_hash="hash_payload_conflict",
        response_status_code=409,
        response_body_json='{"error": "conflict"}',
    )
    async with db_session.begin_nested():
        db_session.add(rec2)
        with pytest.raises(IntegrityError):
            await db_session.flush()


@pytest.mark.anyio
async def test_transaction_rollback_preserves_clean_state(db_session: AsyncSession):
    """Kiểm tra giao dịch bị lỗi được rollback hoàn toàn, không lưu rác."""
    principal, order, _ = await create_base_order(db_session)
    test_event_id = uid("ev_rollback")

    try:
        async with db_session.begin_nested():
            audit = AuditEvent(
                event_id=test_event_id,
                trace_id="trace_test_rb",
                actor_id=principal.principal_id,
                actor_role="customer",
                action="test_action",
                target_type="order",
                target_id=order.order_id,
            )
            db_session.add(audit)
            raise RuntimeError("Giả lập lỗi bất ngờ giữa giao dịch nghiệp vụ")
    except RuntimeError:
        pass

    result = await db_session.execute(
        select(AuditEvent).where(AuditEvent.event_id == test_event_id)
    )
    assert result.scalar_one_or_none() is None
