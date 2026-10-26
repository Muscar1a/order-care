"""Kiểm thử tạo hội thoại, lưu tin nhắn, thứ tự và tính chống trùng — M1-03."""

import asyncio
import sys
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from order_care.conversations import (
    ConversationService,
    IdempotencyConflictError,
)

from order_care.auth.guard import ResourceNotFoundError
from order_care.db.config import db_settings
from order_care.db.models import Base, Order, Principal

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


async def create_fixture_users_and_orders(session: AsyncSession):
    """Tạo người dùng và đơn hàng với ID duy nhất."""
    suffix = uuid.uuid4().hex[:8]
    cust1_id = f"p_cust1_{suffix}"
    cust2_id = f"p_cust2_{suffix}"
    agent_id = f"p_agent_{suffix}"

    cust_map1 = f"cust_map1_{suffix}"
    cust_map2 = f"cust_map2_{suffix}"

    ord1_id = f"ord_cust1_{suffix}"
    ord2_id = f"ord_cust2_{suffix}"

    cust1 = Principal(
        principal_id=cust1_id,
        username=f"user1_{suffix}",
        password_hash="dummy_hash",
        role="customer",
        full_name="Customer 1",
        customer_id_mapping=cust_map1,
    )
    cust2 = Principal(
        principal_id=cust2_id,
        username=f"user2_{suffix}",
        password_hash="dummy_hash",
        role="customer",
        full_name="Customer 2",
        customer_id_mapping=cust_map2,
    )
    agent = Principal(
        principal_id=agent_id,
        username=f"agent_{suffix}",
        password_hash="dummy_hash",
        role="support_agent",
        full_name="Support Agent",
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

    session.add_all([cust1, cust2, agent, ord1, ord2])
    await session.commit()
    return {
        "cust1": cust1,
        "cust2": cust2,
        "agent": agent,
        "ord1": ord1,
        "ord2": ord2,
    }


@pytest.mark.anyio
async def test_create_conversation_with_order_ownership(db_session: AsyncSession):
    """Tạo hội thoại và kiểm tra quyền sở hữu đơn hàng liên kết."""
    fixtures = await create_fixture_users_and_orders(db_session)
    service = ConversationService()
    cust1 = fixtures["cust1"]
    ord1 = fixtures["ord1"]
    ord2 = fixtures["ord2"]

    # 1. Khách 1 tạo hội thoại không chọn đơn
    conv_no_order = await service.create_conversation(db_session, cust1)
    assert conv_no_order.conversation_id.startswith("conv_")
    assert conv_no_order.principal_id == cust1.principal_id
    assert conv_no_order.selected_order_id is None

    # 2. Khách 1 tạo hội thoại với đơn hàng của chính mình -> Thành công
    conv_with_own_order = await service.create_conversation(
        db_session, cust1, selected_order_id=ord1.order_id
    )
    assert conv_with_own_order.selected_order_id == ord1.order_id

    # 3. Khách 1 tạo hội thoại với đơn hàng của Khách 2 -> Bị từ chối bằng ResourceNotFoundError
    with pytest.raises(ResourceNotFoundError):
        await service.create_conversation(
            db_session, cust1, selected_order_id=ord2.order_id
        )


@pytest.mark.anyio
async def test_message_ordering_and_persistence(db_session: AsyncSession):
    """Gửi nhiều tin nhắn và bảo đảm số thứ tự tăng dần khi đọc lại lịch sử."""
    fixtures = await create_fixture_users_and_orders(db_session)
    service = ConversationService()
    cust1 = fixtures["cust1"]

    conv = await service.create_conversation(db_session, cust1)
    conv_id = conv.conversation_id

    # Gửi lần lượt 3 tin nhắn
    msg1 = await service.add_message(
        db_session, cust1, conv_id, "Xin chào, tôi muốn kiểm tra đơn hàng."
    )
    msg2 = await service.add_message(
        db_session, cust1, conv_id, "Đơn hàng của tôi giao trễ.", sender_role="customer"
    )
    msg3 = await service.add_message(
        db_session,
        cust1,
        conv_id,
        "Hệ thống đang kiểm tra đơn của bạn.",
        sender_role="assistant",
    )

    await db_session.commit()

    # Kiểm tra thứ tự trực tiếp lúc tạo
    assert msg1.message_order == 1
    assert msg2.message_order == 2
    assert msg3.message_order == 3

    # Đọc lại lịch sử từ cơ sở dữ liệu
    history = await service.get_history(db_session, cust1, conv_id)
    assert len(history) == 3
    assert [m.message_order for m in history] == [1, 2, 3]
    assert history[0].content == "Xin chào, tôi muốn kiểm tra đơn hàng."
    assert history[1].content == "Đơn hàng của tôi giao trễ."
    assert history[2].content == "Hệ thống đang kiểm tra đơn của bạn."


@pytest.mark.anyio
async def test_cross_customer_conversation_isolation(db_session: AsyncSession):
    """Khách hàng khác không thể đọc lịch sử hoặc gửi tin vào hội thoại không thuộc về mình."""
    fixtures = await create_fixture_users_and_orders(db_session)
    service = ConversationService()
    cust1 = fixtures["cust1"]
    cust2 = fixtures["cust2"]

    conv = await service.create_conversation(db_session, cust1)
    conv_id = conv.conversation_id

    await service.add_message(db_session, cust1, conv_id, "Tin nhắn của khách 1.")
    await db_session.commit()

    # Khách 2 cố đọc lịch sử của Khách 1 -> Bị từ chối
    with pytest.raises(ResourceNotFoundError):
        await service.get_history(db_session, cust2, conv_id)

    # Khách 2 cố gửi tin vào hội thoại của Khách 1 -> Bị từ chối
    with pytest.raises(ResourceNotFoundError):
        await service.add_message(db_session, cust2, conv_id, "Khách 2 gửi xen ngang.")


@pytest.mark.anyio
async def test_idempotency_handling_on_messages(db_session: AsyncSession):
    """Gửi lại cùng idempotency_key không sinh tin nhắn trùng; đổi nội dung ném lỗi xung đột."""
    fixtures = await create_fixture_users_and_orders(db_session)
    service = ConversationService()
    cust1 = fixtures["cust1"]

    conv = await service.create_conversation(db_session, cust1)
    conv_id = conv.conversation_id
    idemp_key = f"key_retry_{uuid.uuid4().hex[:8]}"
    content = "Tôi yêu cầu kiểm tra tiến độ giao hàng."

    # 1. Gửi tin nhắn lần đầu với khóa chống trùng
    msg_first = await service.add_message(
        db_session, cust1, conv_id, content, idempotency_key=idemp_key
    )
    await db_session.commit()
    assert msg_first.message_order == 1

    # 2. Gửi lại chính xác tin nhắn với cùng khóa (Mô phỏng bấm hai lần hoặc mạng chập chờn)
    msg_retry = await service.add_message(
        db_session, cust1, conv_id, content, idempotency_key=idemp_key
    )
    await db_session.commit()

    # Phải trả về cùng đối tượng tin nhắn đã lưu trước đó
    assert msg_retry.message_id == msg_first.message_id
    assert msg_retry.message_order == 1

    # Xác nhận cơ sở dữ liệu chỉ có duy nhất 1 tin nhắn
    history = await service.get_history(db_session, cust1, conv_id)
    assert len(history) == 1

    # 3. Gửi lại cùng khóa nhưng đổi nội dung -> Ném lỗi xung đột IdempotencyConflictError
    with pytest.raises(IdempotencyConflictError):
        await service.add_message(
            db_session,
            cust1,
            conv_id,
            "Nội dung đã bị thay đổi.",
            idempotency_key=idemp_key,
        )


@pytest.mark.anyio
async def test_agent_can_read_customer_history(db_session: AsyncSession):
    """Nhân viên hỗ trợ có quyền đọc lịch sử hội thoại của khách để xử lý ca."""
    fixtures = await create_fixture_users_and_orders(db_session)
    service = ConversationService()
    cust1 = fixtures["cust1"]
    agent = fixtures["agent"]

    conv = await service.create_conversation(db_session, cust1)
    conv_id = conv.conversation_id

    await service.add_message(
        db_session, cust1, conv_id, "Khách hàng cần nhân viên hỗ trợ."
    )
    await db_session.commit()

    # Nhân viên đọc lịch sử hội thoại của khách hàng
    history = await service.get_history(db_session, agent, conv_id)
    assert len(history) == 1
    assert history[0].content == "Khách hàng cần nhân viên hỗ trợ."
