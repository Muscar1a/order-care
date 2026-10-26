"""Kiểm thử tạo hội thoại, lưu tin nhắn, thứ tự và tính chống trùng — M1-03."""

import asyncio
import sys
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

import order_care.app as api_module
from order_care.auth import AuthService, PermissionDeniedError

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from order_care.auth.guard import ResourceNotFoundError
from order_care.conversations import (
    ConversationInputError,
    ConversationService,
    IdempotencyConflictError,
)
from order_care.db.models import (
    Conversation,
    IdempotencyRecord,
    Message,
    Order,
    Principal,
    Scenario,
)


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
        db_session,
        cust1,
        conv_id,
        "Xin chào, tôi muốn kiểm tra đơn hàng.",
        idempotency_key=f"message-{uuid.uuid4().hex}",
    )
    msg2 = await service.add_message(
        db_session,
        cust1,
        conv_id,
        "Đơn hàng của tôi giao trễ.",
        idempotency_key=f"message-{uuid.uuid4().hex}",
    )
    msg3 = await service.add_message(
        db_session,
        cust1,
        conv_id,
        "Tôi cần biết ngày giao dự kiến.",
        idempotency_key=f"message-{uuid.uuid4().hex}",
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
    assert history[2].content == "Tôi cần biết ngày giao dự kiến."


@pytest.mark.anyio
async def test_cross_customer_conversation_isolation(db_session: AsyncSession):
    """Khách hàng khác không thể đọc lịch sử hoặc gửi tin vào hội thoại không thuộc về mình."""
    fixtures = await create_fixture_users_and_orders(db_session)
    service = ConversationService()
    cust1 = fixtures["cust1"]
    cust2 = fixtures["cust2"]

    conv = await service.create_conversation(db_session, cust1)
    conv_id = conv.conversation_id

    await service.add_message(
        db_session,
        cust1,
        conv_id,
        "Tin nhắn của khách 1.",
        idempotency_key=f"message-{uuid.uuid4().hex}",
    )
    await db_session.commit()

    # Khách 2 cố đọc lịch sử của Khách 1 -> Bị từ chối
    with pytest.raises(ResourceNotFoundError):
        await service.get_history(db_session, cust2, conv_id)

    # Khách 2 cố gửi tin vào hội thoại của Khách 1 -> Bị từ chối
    with pytest.raises(ResourceNotFoundError):
        await service.add_message(
            db_session,
            cust2,
            conv_id,
            "Khách 2 gửi xen ngang.",
            idempotency_key=f"message-{uuid.uuid4().hex}",
        )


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
        db_session,
        cust1,
        conv_id,
        "Khách hàng cần nhân viên hỗ trợ.",
        idempotency_key=f"message-{uuid.uuid4().hex}",
    )
    await db_session.commit()

    # Nhân viên đọc lịch sử hội thoại của khách hàng
    history = await service.get_history(db_session, agent, conv_id)
    assert len(history) == 1
    assert history[0].content == "Khách hàng cần nhân viên hỗ trợ."

    with pytest.raises(PermissionDeniedError):
        await service.add_message(
            db_session, agent, conv_id, "Tin của nhân viên.", idempotency_key="staff"
        )
    with pytest.raises(PermissionDeniedError):
        await service.create_conversation(db_session, agent)


@pytest.mark.anyio
async def test_idempotency_key_cannot_move_between_conversations(db_session):
    fixtures = await create_fixture_users_and_orders(db_session)
    service = ConversationService()
    owner = fixtures["cust1"]
    first = await service.create_conversation(db_session, owner)
    second = await service.create_conversation(db_session, owner)
    await service.add_message(
        db_session, owner, first.conversation_id, "Xin chào.", idempotency_key="shared"
    )
    await db_session.commit()

    with pytest.raises(IdempotencyConflictError):
        await service.add_message(
            db_session,
            owner,
            second.conversation_id,
            "Xin chào.",
            idempotency_key="shared",
        )
    assert await service.get_history(db_session, owner, second.conversation_id) == []


@pytest.mark.anyio
async def test_broken_replay_does_not_create_another_message(db_session):
    fixtures = await create_fixture_users_and_orders(db_session)
    owner = fixtures["cust1"]
    service = ConversationService()
    conversation = await service.create_conversation(db_session, owner)
    db_session.add(
        IdempotencyRecord(
            record_id=f"idemp_{uuid.uuid4().hex}",
            principal_id=owner.principal_id,
            scope="messages",
            idempotency_key="broken-key",
            request_payload_hash="missing-message",
            response_status_code=200,
            response_body_json='{"message_id":"missing"}',
        )
    )
    await db_session.commit()
    with pytest.raises(RuntimeError, match="thiếu tin nhắn"):
        await service.add_message(
            db_session,
            owner,
            conversation.conversation_id,
            "Tin.",
            idempotency_key="broken-key",
        )
    assert (
        await service.get_history(db_session, owner, conversation.conversation_id) == []
    )


@pytest.mark.anyio
@pytest.mark.parametrize(
    "content,key",
    [(" ", "k"), ("x" * 4001, "k"), ("x", " "), ("x", "k" * 129)],
    ids=["blank-message", "long-message", "blank-key", "long-key"],
)
async def test_message_input_validation(db_session, content, key):
    fixtures = await create_fixture_users_and_orders(db_session)
    with pytest.raises(ConversationInputError):
        await ConversationService().add_message(
            db_session, fixtures["cust1"], "missing", content, idempotency_key=key
        )


@pytest.mark.anyio
async def test_scenario_validation_and_foreign_key(db_session):
    fixtures = await create_fixture_users_and_orders(db_session)
    owner = fixtures["cust1"]
    with pytest.raises(ResourceNotFoundError):
        await ConversationService().create_conversation(
            db_session, owner, scenario_id="missing"
        )
    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(
                Conversation(
                    conversation_id=f"conv_{uuid.uuid4().hex}",
                    principal_id=owner.principal_id,
                    scenario_id="missing",
                )
            )
            await db_session.flush()
    scenario = Scenario(
        scenario_id=f"scenario_{uuid.uuid4().hex}",
        scenario_name="M1 fixture",
        description="Synthetic scenario for conversation storage.",
        dataset_release_id="m1-tests-v1",
        generator_version="m1-tests-v1",
        generator_seed=1,
        business_time="2018-05-01T00:00:00-03:00",
        modified_fields_json="{}",
        expected_flow="lookup",
    )
    db_session.add(scenario)
    await db_session.flush()
    conversation = await ConversationService().create_conversation(
        db_session, owner, scenario_id=scenario.scenario_id
    )
    assert conversation.scenario_id == scenario.scenario_id


@pytest.mark.anyio
async def test_concurrent_messages_and_fresh_history(db_session, test_engine):
    fixtures = await create_fixture_users_and_orders(db_session)
    owner = fixtures["cust1"]
    service = ConversationService()
    conversation = await service.create_conversation(db_session, owner)
    conversation_id, owner_id = conversation.conversation_id, owner.principal_id
    await db_session.commit()
    factory = async_sessionmaker(test_engine, expire_on_commit=False)

    async def send(key, content):
        async with factory() as session, session.begin():
            principal = await session.get(Principal, owner_id)
            message = await service.add_message(
                session, principal, conversation_id, content, idempotency_key=key
            )
            receipt = message.message_id, message.message_order
        return receipt

    first, second = await asyncio.wait_for(
        asyncio.gather(send("first", "Một."), send("second", "Hai.")), timeout=10
    )
    assert first[0] != second[0]
    assert {first[1], second[1]} == {1, 2}
    retry_a, retry_b = await asyncio.wait_for(
        asyncio.gather(send("retry", "Gửi lại."), send("retry", "Gửi lại.")), timeout=10
    )
    assert retry_a == retry_b
    assert retry_a[1] == 3
    async with factory() as reader:
        principal = await reader.get(Principal, owner_id)
        history = await service.get_history(reader, principal, conversation_id)
        assert [message.message_order for message in history] == [1, 2, 3]


@pytest.mark.anyio
async def test_concurrent_key_reuse_in_different_conversations(db_session, test_engine):
    fixtures = await create_fixture_users_and_orders(db_session)
    owner = fixtures["cust1"]
    service = ConversationService()
    conversations = [
        await service.create_conversation(db_session, owner) for _ in range(2)
    ]
    owner_id = owner.principal_id
    await db_session.commit()
    factory = async_sessionmaker(test_engine, expire_on_commit=False)

    async def send(conversation_id):
        try:
            async with factory() as session, session.begin():
                principal = await session.get(Principal, owner_id)
                await service.add_message(
                    session, principal, conversation_id, "Tin.", idempotency_key="same"
                )
            return "saved"
        except IdempotencyConflictError:
            return "conflict"

    results = await asyncio.wait_for(
        asyncio.gather(*(send(c.conversation_id) for c in conversations)), timeout=10
    )
    assert sorted(results) == ["conflict", "saved"]


@pytest.fixture
async def conversation_api(db_session, test_engine, monkeypatch):
    fixtures = await create_fixture_users_and_orders(db_session)
    user_session, raw_token = await AuthService().create_session(
        db_session, fixtures["cust1"].principal_id
    )
    await db_session.commit()
    factory = async_sessionmaker(test_engine, expire_on_commit=False)

    @asynccontextmanager
    async def test_transaction_scope():
        async with factory() as session, session.begin():
            yield session

    monkeypatch.setattr(api_module, "transaction_scope", test_transaction_scope)
    async with AsyncClient(
        transport=ASGITransport(app=api_module.app),
        base_url="https://testserver",
        cookies={"order_care_session": raw_token},
        headers={"X-CSRF-Token": user_session.csrf_token},
    ) as client:
        yield client, fixtures, user_session, raw_token


@pytest.mark.anyio
async def test_conversation_api_contract(conversation_api):
    client, fixtures, _, _ = conversation_api
    created = await client.post(
        "/conversations", json={"selected_order_id": fixtures["ord1"].order_id}
    )
    assert created.status_code == 201
    conversation_id = created.json()["conversation_id"]
    url = f"/conversations/{conversation_id}/messages"
    payload = {"content": "Xin chào.", "idempotency_key": "api-key"}
    first = await client.post(url, json=payload)
    repeated = await client.post(url, json=payload)
    assert first.status_code == repeated.status_code == 200
    assert first.json() == repeated.json()
    assert first.json()["turn_id"] == first.json()["message"]["message_id"]
    assert first.json()["message"]["sender_role"] == "customer"
    changed = await client.post(url, json={**payload, "content": "Nội dung khác."})
    assert changed.status_code == 409
    other = await client.post("/conversations", json={})
    assert other.status_code == 201
    cross = await client.post(
        f"/conversations/{other.json()['conversation_id']}/messages", json=payload
    )
    assert cross.status_code == 409
    history = await client.get(f"/conversations/{conversation_id}")
    assert history.status_code == 200
    assert history.json()["selected_order_id"] == fixtures["ord1"].order_id
    assert len(history.json()["messages"]) == 1
    assert (
        await client.get(f"/conversations/{conversation_id}?limit=0")
    ).status_code == 422


@pytest.mark.anyio
async def test_api_ownership_roles_and_csrf(conversation_api, db_session):
    client, fixtures, _, _ = conversation_api
    service = ConversationService()
    other = await service.create_conversation(db_session, fixtures["cust2"])
    await db_session.commit()
    assert (
        await client.get(f"/conversations/{other.conversation_id}")
    ).status_code == 404
    assert (await client.get("/conversations/missing")).status_code == 404
    assert (
        await client.post(
            f"/conversations/{other.conversation_id}/messages",
            json={"content": "Tin.", "idempotency_key": "k"},
        )
    ).status_code == 404
    assert (
        await client.post(
            "/conversations", json={"selected_order_id": fixtures["ord2"].order_id}
        )
    ).status_code == 404
    for extra in (
        {"principal_id": fixtures["cust2"].principal_id},
        {"scenario_id": "other"},
    ):
        assert (await client.post("/conversations", json=extra)).status_code == 422
    created = await client.post("/conversations", json={})
    url = f"/conversations/{created.json()['conversation_id']}/messages"
    for payload in (
        {"content": "Tin.", "idempotency_key": "k", "sender_role": "system"},
        {"content": "x" * 4001, "idempotency_key": "k"},
        {"content": " ", "idempotency_key": "k"},
        {"content": "Tin."},
    ):
        assert (await client.post(url, json=payload)).status_code == 422
    client.headers["X-CSRF-Token"] = "wrong"
    assert (await client.post("/conversations", json={})).status_code == 403
    client.headers.pop("X-CSRF-Token")
    assert (await client.post("/conversations", json={})).status_code == 403
    staff_session, staff_token = await AuthService().create_session(
        db_session, fixtures["agent"].principal_id
    )
    await db_session.commit()
    client.cookies.set("order_care_session", staff_token)
    client.headers["X-CSRF-Token"] = staff_session.csrf_token
    assert (
        await client.get(f"/conversations/{created.json()['conversation_id']}")
    ).status_code == 200
    assert (
        await client.post(url, json={"content": "Tin.", "idempotency_key": "k"})
    ).status_code == 403
    assert (await client.post("/conversations", json={})).status_code == 403
    client.cookies.clear()
    assert (
        await client.get(f"/conversations/{created.json()['conversation_id']}")
    ).status_code == 401


@pytest.mark.anyio
@pytest.mark.parametrize("state", ["expired", "revoked"])
async def test_api_invalid_session(conversation_api, db_session, state):
    client, _, user_session, _ = conversation_api
    if state == "expired":
        user_session.expires_at_utc = datetime.now(timezone.utc) - timedelta(seconds=1)
    else:
        user_session.is_revoked = True
    await db_session.commit()
    assert (await client.get("/conversations/missing")).status_code == 401


@pytest.mark.anyio
async def test_api_unknown_role_has_no_read_access(conversation_api, db_session):
    client, fixtures, _, _ = conversation_api
    created = await client.post("/conversations", json={})
    assert created.status_code == 201
    fixtures["cust1"].role = "unknown"
    await db_session.commit()
    response = await client.get(f"/conversations/{created.json()['conversation_id']}")
    assert response.status_code == 403


@pytest.mark.anyio
async def test_api_commit_failure_does_not_save_message(
    conversation_api, db_session, monkeypatch
):
    client, _, _, _ = conversation_api
    created = await client.post("/conversations", json={})
    conversation_id = created.json()["conversation_id"]
    original_scope = api_module.transaction_scope

    @asynccontextmanager
    async def failed_scope():
        async with original_scope() as session:
            yield session
            raise RuntimeError("Failure before commit")

    monkeypatch.setattr(api_module, "transaction_scope", failed_scope)
    with pytest.raises(RuntimeError, match="Failure before commit"):
        await client.post(
            f"/conversations/{conversation_id}/messages",
            json={"content": "Tin.", "idempotency_key": "rollback-key"},
        )
    assert (
        await db_session.scalars(
            select(Message).where(Message.conversation_id == conversation_id)
        )
    ).all() == []
    assert (
        await db_session.scalars(
            select(IdempotencyRecord).where(
                IdempotencyRecord.idempotency_key == "rollback-key"
            )
        )
    ).all() == []
