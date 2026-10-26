"""Kiểm thử xác thực, phiên và kiểm soát phân quyền — M1-02, FR-01, NFR-05."""

import asyncio
from datetime import datetime, timedelta, timezone
import sys
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from order_care.auth import (
    AccessGuard,
    AuthService,
    PermissionDeniedError,
    ResourceNotFoundError,
)
from order_care.db.config import db_settings
from order_care.db.models import (
    ActionQuote,
    ActionRequest,
    Base,
    Conversation,
    Order,
    Principal,
    SupportCase,
    UserSession,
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


async def create_fixture_data(session: AsyncSession):
    """Tạo người dùng mẫu, đơn hàng, hội thoại, ca và đề nghị với ID duy nhất."""
    auth_service = AuthService()
    password_plain = "SecuredPassword@2026!"
    hashed_pwd = auth_service.hash_password(password_plain)
    suffix = uuid.uuid4().hex[:8]

    p_cust1_id = f"p_cust_1_{suffix}"
    p_cust2_id = f"p_cust_2_{suffix}"
    p_agent1_id = f"p_agent_1_{suffix}"
    p_appr1_id = f"p_appr_1_{suffix}"

    cust_map1 = f"cust_map_1_{suffix}"
    cust_map2 = f"cust_map_2_{suffix}"

    ord1_id = f"ord_alice_{suffix}"
    ord2_id = f"ord_bob_{suffix}"
    conv1_id = f"conv_alice_{suffix}"
    conv2_id = f"conv_bob_{suffix}"
    case1_id = f"case_alice_{suffix}"
    case2_id = f"case_bob_{suffix}"
    quote1_id = f"quote_alice_{suffix}"
    req1_id = f"req_alice_{suffix}"

    cust1 = Principal(
        principal_id=p_cust1_id,
        username=f"customer_alice_{suffix}",
        password_hash=hashed_pwd,
        role="customer",
        full_name="Alice Customer",
        customer_id_mapping=cust_map1,
    )
    cust2 = Principal(
        principal_id=p_cust2_id,
        username=f"customer_bob_{suffix}",
        password_hash=hashed_pwd,
        role="customer",
        full_name="Bob Customer",
        customer_id_mapping=cust_map2,
    )
    agent = Principal(
        principal_id=p_agent1_id,
        username=f"agent_carol_{suffix}",
        password_hash=hashed_pwd,
        role="support_agent",
        full_name="Carol Agent",
    )
    approver = Principal(
        principal_id=p_appr1_id,
        username=f"approver_dave_{suffix}",
        password_hash=hashed_pwd,
        role="approver",
        full_name="Dave Approver",
    )

    ord1 = Order(
        order_id=ord1_id,
        customer_id=cust_map1,
        order_status="delivered",
        order_purchase_timestamp="2018-05-01 10:00:00",
        order_estimated_delivery_date="2018-05-15 00:00:00",
    )
    ord2 = Order(
        order_id=ord2_id,
        customer_id=cust_map2,
        order_status="processing",
        order_purchase_timestamp="2018-05-02 10:00:00",
        order_estimated_delivery_date="2018-05-16 00:00:00",
    )

    conv1 = Conversation(
        conversation_id=conv1_id,
        principal_id=p_cust1_id,
        selected_order_id=ord1_id,
    )
    conv2 = Conversation(
        conversation_id=conv2_id,
        principal_id=p_cust2_id,
        selected_order_id=ord2_id,
    )

    case1 = SupportCase(
        case_id=case1_id,
        order_id=ord1_id,
        principal_id=p_cust1_id,
        issue_type="late_delivery",
        source="customer_chat",
        status="open",
    )
    case2 = SupportCase(
        case_id=case2_id,
        order_id=ord2_id,
        principal_id=p_cust2_id,
        issue_type="cancel_request",
        source="customer_chat",
        status="open",
    )

    now = datetime.now(timezone.utc)
    quote1 = ActionQuote(
        quote_id=quote1_id,
        order_id=ord1_id,
        principal_id=p_cust1_id,
        action_type="refund",
        amount_centavos=5000,
        reason="Giao trễ hạn",
        policy_clause_id="REF-01",
        policy_version="DEMO-1",
        quote_hash=f"hash_{suffix}",
        confirmation_token=f"tok_{suffix}",
        expires_at_utc=now + timedelta(minutes=15),
    )
    req1 = ActionRequest(
        request_id=req1_id,
        order_id=ord1_id,
        principal_id=p_cust1_id,
        action_type="refund",
        amount_centavos=5000,
        reason="Giao trễ hạn",
        policy_clause_id="REF-01",
        policy_version="DEMO-1",
        quote_id=quote1_id,
        status="pending_approval",
        approval_expires_at_utc=now + timedelta(hours=24),
    )

    session.add_all(
        [
            cust1,
            cust2,
            agent,
            approver,
            ord1,
            ord2,
            conv1,
            conv2,
            case1,
            case2,
            quote1,
            req1,
        ]
    )
    await session.commit()
    return {
        "cust1": cust1,
        "cust2": cust2,
        "agent": agent,
        "approver": approver,
        "ord1": ord1,
        "ord2": ord2,
        "conv1": conv1,
        "conv2": conv2,
        "case1": case1,
        "case2": case2,
        "quote1": quote1,
        "req1": req1,
        "password": password_plain,
    }


@pytest.mark.anyio
async def test_authentication_and_session_lifecycle(db_session: AsyncSession):
    """Kiểm tra xác thực, tạo phiên, đọc phiên và thu hồi phiên."""
    fixtures = await create_fixture_data(db_session)
    auth = AuthService()
    cust1 = fixtures["cust1"]

    # 1. Đăng nhập đúng thông tin
    principal = await auth.authenticate(
        db_session, cust1.username, fixtures["password"]
    )
    assert principal is not None
    assert principal.principal_id == cust1.principal_id

    # 2. Đăng nhập sai mật khẩu
    wrong_principal = await auth.authenticate(
        db_session, cust1.username, "WrongPassword@123"
    )
    assert wrong_principal is None

    # 3. Tạo phiên và đọc lại
    user_sess, raw_token = await auth.create_session(db_session, principal.principal_id)
    await db_session.commit()

    loaded = await auth.get_session_by_token(db_session, raw_token)
    assert loaded is not None
    loaded_sess, loaded_principal = loaded
    assert loaded_sess.session_id == user_sess.session_id
    assert loaded_principal.username == cust1.username

    # 4. Thu hồi phiên (đăng xuất)
    revoked = await auth.revoke_session(db_session, raw_token)
    assert revoked is True
    await db_session.commit()

    # Đọc lại phiên đã thu hồi -> Trả về None
    re_loaded = await auth.get_session_by_token(db_session, raw_token)
    assert re_loaded is None


@pytest.mark.anyio
async def test_cross_customer_isolation_and_anti_enumeration(db_session: AsyncSession):
    """Khách hàng không đọc chéo đơn, hội thoại, ca hoặc đề nghị của khách khác."""
    fixtures = await create_fixture_data(db_session)
    guard = AccessGuard()
    cust1 = fixtures["cust1"]
    cust2 = fixtures["cust2"]
    ord1_id = fixtures["ord1"].order_id
    ord2_id = fixtures["ord2"].order_id

    # 1. Truy cập đơn hàng
    # Khách 1 đọc đơn của mình -> Thành công
    order_own = await guard.get_accessible_order(db_session, cust1, ord1_id)
    assert order_own.order_id == ord1_id

    # Khách 1 đọc đơn của Khách 2 -> Bị từ chối bằng ResourceNotFoundError
    with pytest.raises(ResourceNotFoundError) as exc_cross_order:
        await guard.get_accessible_order(db_session, cust1, ord2_id)

    # Khách 1 đọc đơn không tồn tại
    non_existent_id = f"ord_non_existent_{uuid.uuid4().hex[:8]}"
    with pytest.raises(ResourceNotFoundError) as exc_non_existent:
        await guard.get_accessible_order(db_session, cust1, non_existent_id)

    # Anti-enumeration: Thông báo lỗi và kiểu ngoại lệ phải giống hệt nhau
    assert str(exc_cross_order.value) == f"Không tìm thấy đơn hàng '{ord2_id}'."
    assert (
        str(exc_non_existent.value) == f"Không tìm thấy đơn hàng '{non_existent_id}'."
    )

    # 2. Truy cập hội thoại
    conv1_id = fixtures["conv1"].conversation_id
    conv2_id = fixtures["conv2"].conversation_id
    conv_own = await guard.get_accessible_conversation(db_session, cust1, conv1_id)
    assert conv_own.conversation_id == conv1_id

    with pytest.raises(ResourceNotFoundError):
        await guard.get_accessible_conversation(db_session, cust1, conv2_id)

    # 3. Truy cập ca hỗ trợ
    case1_id = fixtures["case1"].case_id
    case2_id = fixtures["case2"].case_id
    case_own = await guard.get_accessible_support_case(db_session, cust1, case1_id)
    assert case_own.case_id == case1_id

    with pytest.raises(ResourceNotFoundError):
        await guard.get_accessible_support_case(db_session, cust1, case2_id)

    # 4. Truy cập đề nghị hành động
    req1_id = fixtures["req1"].request_id
    req_own = await guard.get_accessible_action_request(db_session, cust1, req1_id)
    assert req_own.request_id == req1_id

    with pytest.raises(ResourceNotFoundError):
        await guard.get_accessible_action_request(db_session, cust2, req1_id)


@pytest.mark.anyio
async def test_role_permissions_and_approval_authority(db_session: AsyncSession):
    """Chỉ approver mới có quyền duyệt đề nghị; khách hàng và nhân viên bị từ chối."""
    fixtures = await create_fixture_data(db_session)
    guard = AccessGuard()

    cust1 = fixtures["cust1"]
    agent = fixtures["agent"]
    approver = fixtures["approver"]

    # Khách hàng thử duyệt -> Ném PermissionDeniedError
    assert guard.can_approve(cust1) is False
    with pytest.raises(PermissionDeniedError):
        guard.assert_can_approve(cust1)

    # Nhân viên hỗ trợ thử duyệt -> Ném PermissionDeniedError
    assert guard.can_approve(agent) is False
    with pytest.raises(PermissionDeniedError):
        guard.assert_can_approve(agent)

    # Người duyệt -> Hợp lệ
    assert guard.can_approve(approver) is True
    guard.assert_can_approve(approver)  # Không ném ngoại lệ


@pytest.mark.anyio
async def test_agent_and_approver_cross_access(db_session: AsyncSession):
    """Nhân viên và người duyệt có thể đọc đơn và ca của khách để phục vụ xử lý."""
    fixtures = await create_fixture_data(db_session)
    guard = AccessGuard()
    agent = fixtures["agent"]
    approver = fixtures["approver"]
    ord1_id = fixtures["ord1"].order_id
    ord2_id = fixtures["ord2"].order_id

    # Nhân viên đọc đơn của khách Alice
    ord_agent = await guard.get_accessible_order(db_session, agent, ord1_id)
    assert ord_agent.order_id == ord1_id

    # Người duyệt đọc đơn của khách Bob
    ord_appr = await guard.get_accessible_order(db_session, approver, ord2_id)
    assert ord_appr.order_id == ord2_id
