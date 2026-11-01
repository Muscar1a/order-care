"""Kiểm thử duy trì ngữ cảnh nhiều lượt M2-02 — PRD FR-02."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from order_care.auth.guard import AccessGuard, ResourceNotFoundError
from order_care.conversations.context import (
    ConversationContextManager,
    OrderResolutionResult,
)
from order_care.conversations.service import ConversationService
from order_care.db.models import Conversation, Message, Order, Principal, Scenario
from order_care.quotes.service import QuoteService


def make_mock_principal(
    principal_id: str = "prin_cust_1",
    role: str = "customer",
    customer_id_mapping: str = "cust_olist_1",
) -> Principal:
    principal = MagicMock(spec=Principal)
    principal.principal_id = principal_id
    principal.role = role
    principal.customer_id_mapping = customer_id_mapping
    return principal


def make_mock_conversation(
    conversation_id: str = "conv_001",
    principal_id: str = "prin_cust_1",
    selected_order_id: str | None = None,
    scenario_id: str | None = None,
) -> Conversation:
    conv = MagicMock(spec=Conversation)
    conv.conversation_id = conversation_id
    conv.principal_id = principal_id
    conv.selected_order_id = selected_order_id
    conv.scenario_id = scenario_id
    return conv


@pytest.mark.anyio
async def test_anaphoric_reference_with_selected_order():
    """Kiểm tra câu hỏi dùng 'đơn đó' trỏ vào đơn đang chọn trong phiên."""
    session = AsyncMock()
    principal = make_mock_principal()
    conv = make_mock_conversation(selected_order_id="dev_ord_027")

    guard = MagicMock(spec=AccessGuard)
    guard.get_accessible_conversation = AsyncMock(return_value=conv)

    mgr = ConversationContextManager(guard=guard)
    mgr.get_customer_orders = AsyncMock(return_value=["dev_ord_027", "dev_ord_028"])

    # Lượt 1: Khách hỏi ngày giao của 'đơn đó'
    res = await mgr.resolve_order_context(
        session=session,
        principal=principal,
        conversation_id="conv_001",
        user_text="Ngày giao của đơn đó là khi nào?",
    )

    assert res.selected_order_id == "dev_ord_027"
    assert not res.needs_clarification
    assert not res.order_switched

    # Kiểm tra cả câu tiếng Anh: "When was that order delivered?"
    res_en = await mgr.resolve_order_context(
        session=session,
        principal=principal,
        conversation_id="conv_001",
        user_text="When was that order delivered?",
    )
    assert res_en.selected_order_id == "dev_ord_027"
    assert not res_en.needs_clarification


@pytest.mark.anyio
async def test_anaphoric_reference_without_selected_order_multiple_orders():
    """Khách nói 'đơn đó' khi chưa chọn đơn và có nhiều đơn -> Yêu cầu làm rõ."""
    session = AsyncMock()
    principal = make_mock_principal()
    conv = make_mock_conversation(selected_order_id=None)

    guard = MagicMock(spec=AccessGuard)
    guard.get_accessible_conversation = AsyncMock(return_value=conv)

    mgr = ConversationContextManager(guard=guard)
    mgr.get_customer_orders = AsyncMock(
        return_value=["ord_alpha", "ord_beta", "ord_gamma"]
    )

    res = await mgr.resolve_order_context(
        session=session,
        principal=principal,
        conversation_id="conv_001",
        user_text="Kiểm tra trạng thái đơn đó giúp tôi",
    )

    assert res.selected_order_id is None
    assert res.needs_clarification
    assert res.clarification_message is not None
    assert "nhiều đơn" in res.clarification_message
    assert "ord_alpha" in res.clarification_message


@pytest.mark.anyio
async def test_anaphoric_reference_without_selected_order_single_order():
    """Khách nói 'đơn đó' khi chưa chọn đơn nhưng chỉ có duy nhất 1 đơn -> Tự gán đơn duy nhất."""
    session = AsyncMock()
    principal = make_mock_principal()
    conv = make_mock_conversation(selected_order_id=None)

    guard = MagicMock(spec=AccessGuard)
    guard.get_accessible_conversation = AsyncMock(return_value=conv)

    mgr = ConversationContextManager(guard=guard)
    mgr.get_customer_orders = AsyncMock(return_value=["ord_single_001"])

    res = await mgr.resolve_order_context(
        session=session,
        principal=principal,
        conversation_id="conv_001",
        user_text="Khi nào đơn đó giao?",
    )

    assert res.selected_order_id == "ord_single_001"
    assert conv.selected_order_id == "ord_single_001"
    assert not res.needs_clarification


@pytest.mark.anyio
async def test_general_inquiry_clarification_prompt():
    """Khách hỏi chung 'Đơn của tôi đâu?' khi chưa chọn đơn và có nhiều đơn -> Yêu cầu chọn đơn."""
    session = AsyncMock()
    principal = make_mock_principal()
    conv = make_mock_conversation(selected_order_id=None)

    guard = MagicMock(spec=AccessGuard)
    guard.get_accessible_conversation = AsyncMock(return_value=conv)

    mgr = ConversationContextManager(guard=guard)
    mgr.get_customer_orders = AsyncMock(return_value=["ord_01", "ord_02"])

    res = await mgr.resolve_order_context(
        session=session,
        principal=principal,
        conversation_id="conv_001",
        user_text="Cho tôi hỏi đơn hàng của tôi đâu?",
    )

    assert res.selected_order_id is None
    assert res.needs_clarification
    assert "chọn mã đơn" in res.clarification_message


@pytest.mark.anyio
async def test_order_switch_invalidates_previous_quote():
    """Đổi đơn: cập nhật đơn mới và vô hiệu hóa (supersede) đề nghị của đơn trước."""
    session = AsyncMock()
    principal = make_mock_principal()
    conv = make_mock_conversation(selected_order_id="ord_first")

    guard = MagicMock(spec=AccessGuard)
    guard.get_accessible_conversation = AsyncMock(return_value=conv)
    guard.get_accessible_order = AsyncMock(return_value=MagicMock(spec=Order))

    quote_service = MagicMock(spec=QuoteService)
    quote_service.supersede_quotes_for_order = AsyncMock(return_value=1)

    mgr = ConversationContextManager(quote_service=quote_service, guard=guard)
    mgr.get_customer_orders = AsyncMock(return_value=["ord_first", "ord_second"])

    # Khách chuyển sang đơn thứ hai
    res = await mgr.resolve_order_context(
        session=session,
        principal=principal,
        conversation_id="conv_001",
        user_text="Chuyển sang đơn ord_second giúp tôi",
    )

    assert res.selected_order_id == "ord_second"
    assert res.order_switched
    assert res.previous_order_id == "ord_first"
    assert conv.selected_order_id == "ord_second"

    # Kiểm tra đã gọi vô hiệu hóa đề nghị của đơn cũ
    quote_service.supersede_quotes_for_order.assert_awaited_once_with(
        session, principal.principal_id, "ord_first"
    )


@pytest.mark.anyio
async def test_order_switch_rejects_foreign_order():
    """Khách cố gắng chuyển sang đơn của khách khác -> Bị từ chối và giữ nguyên đơn cũ."""
    session = AsyncMock()
    principal = make_mock_principal()
    conv = make_mock_conversation(selected_order_id="ord_my_own")

    guard = MagicMock(spec=AccessGuard)
    guard.get_accessible_conversation = AsyncMock(return_value=conv)
    # Giả lập đơn ngoài quyền bị ResourceNotFoundError
    guard.get_accessible_order = AsyncMock(
        side_effect=ResourceNotFoundError("Không tìm thấy đơn hàng")
    )

    quote_service = MagicMock(spec=QuoteService)
    quote_service.supersede_quotes_for_order = AsyncMock()

    mgr = ConversationContextManager(quote_service=quote_service, guard=guard)
    mgr.get_customer_orders = AsyncMock(return_value=["ord_my_own"])

    with pytest.raises(ResourceNotFoundError):
        await mgr.resolve_order_context(
            session=session,
            principal=principal,
            conversation_id="conv_001",
            user_text="Xem đơn ord_foreign_hacker",
        )

    # Đơn cũ không bị đổi, quote cũ không bị hủy sai
    assert conv.selected_order_id == "ord_my_own"
    quote_service.supersede_quotes_for_order.assert_not_called()


@pytest.mark.anyio
async def test_session_isolation_in_build_llm_messages():
    """Cách ly phiên: build_llm_messages chỉ nạp tin nhắn của đúng phiên."""
    session = AsyncMock()
    principal = make_mock_principal()
    conv_a = make_mock_conversation(
        conversation_id="conv_A",
        selected_order_id="ord_100",
    )

    # Lịch sử của Conv A
    msg_1 = MagicMock(spec=Message)
    msg_1.sender_role = "customer"
    msg_1.content = "Đơn ord_100 khi nào giao?"

    msg_2 = MagicMock(spec=Message)
    msg_2.sender_role = "assistant"
    msg_2.content = "Đơn của bạn dự kiến giao ngày 20/05/2018."

    conv_service = MagicMock(spec=ConversationService)
    conv_service.get_history = AsyncMock(return_value=[msg_1, msg_2])

    guard = MagicMock(spec=AccessGuard)
    guard.get_accessible_conversation = AsyncMock(return_value=conv_a)

    mgr = ConversationContextManager(
        conversation_service=conv_service,
        guard=guard,
    )

    llm_msgs = await mgr.build_llm_messages(
        session=session,
        principal=principal,
        conversation_id="conv_A",
        current_turn_text="Cảm ơn trợ lý",
    )

    # Kiểm tra danh sách tin nhắn
    assert len(llm_msgs) == 4
    assert llm_msgs[0].role == "system"
    assert "ord_100" in llm_msgs[0].content
    assert llm_msgs[1].role == "user"
    assert llm_msgs[1].content == "Đơn ord_100 khi nào giao?"
    assert llm_msgs[2].role == "assistant"
    assert llm_msgs[2].content == "Đơn của bạn dự kiến giao ngày 20/05/2018."
    assert llm_msgs[3].role == "user"
    assert llm_msgs[3].content == "Cảm ơn trợ lý"


def test_order_id_regex_extraction():
    """Kiểm tra trích xuất mã đơn hàng từ các chuỗi hội thoại khác nhau."""
    mgr = ConversationContextManager()
    known = ["ord_001", "dev_ord_026"]

    assert mgr.extract_order_id_from_text("xem đơn dev_ord_026", known) == "dev_ord_026"
    assert (
        mgr.extract_order_id_from_text(
            "Tra cứu e481f51cbdc50e4277641df88744cfd1 giúp tôi", []
        )
        == "e481f51cbdc50e4277641df88744cfd1"
    )
    assert (
        mgr.extract_order_id_from_text("Chuyển sang acceptance_ord_041_2.", [])
        == "acceptance_ord_041_2"
    )
    assert mgr.extract_order_id_from_text("Chào buổi sáng trợ lý", known) is None
