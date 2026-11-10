"""Kiểm thử xử lý nhiều ý định M2-03 — PRD FR-03."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from order_care.conversations.context import (
    ConversationContextManager,
    OrderResolutionResult,
)
from order_care.conversations.intent import (
    IntentClassifier,
    MultiIntentCoordinator,
    UserIntent,
)
from order_care.db.models import Conversation, Principal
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
    selected_order_id: str | None = None,
) -> Conversation:
    conv = MagicMock(spec=Conversation)
    conv.conversation_id = conversation_id
    conv.selected_order_id = selected_order_id
    return conv


def test_classify_pure_read_intents():
    """Kiểm tra câu hỏi kết hợp tra cứu đơn và hỏi chính sách (chỉ đọc)."""
    classifier = IntentClassifier()
    text = "Đơn dev_ord_026 giao khi nào và chính sách hoàn tiền khi giao trễ là gì?"
    result = classifier.analyze(text, current_order_id="dev_ord_026")

    assert not result.has_mutating_intent
    assert not result.requires_clarification
    assert UserIntent.LOOKUP in result.detected_intents
    assert UserIntent.POLICY_INQUIRY in result.detected_intents
    assert result.primary_intent in (UserIntent.LOOKUP, UserIntent.POLICY_INQUIRY)


def test_classify_mixed_read_and_mutating_intent():
    """Kiểm tra câu vừa tra cứu vừa yêu cầu hủy: ưu tiên hủy và giữ tra cứu phụ."""
    classifier = IntentClassifier()
    text = "Tra cứu đơn dev_ord_046 giúp tôi, tôi mua nhầm nên muốn hủy đơn."
    result = classifier.analyze(text, current_order_id="dev_ord_046")

    assert result.has_mutating_intent
    assert result.primary_intent == UserIntent.CANCEL
    assert UserIntent.LOOKUP in result.secondary_intents
    assert not result.requires_clarification
    assert result.detected_reason is not None
    assert "mua nhầm" in result.detected_reason


def test_mutating_intent_missing_order_requires_clarification():
    """Yêu cầu hủy hoặc hoàn tiền nhưng thiếu mã đơn -> Yêu cầu làm rõ."""
    classifier = IntentClassifier()
    text = "Tôi muốn hủy đơn vì đặt nhầm hàng."
    # current_order_id là None
    result = classifier.analyze(text, current_order_id=None)

    assert result.has_mutating_intent
    assert result.primary_intent == UserIntent.CANCEL
    assert result.requires_clarification
    assert "order_id" in result.missing_fields
    assert "mã đơn hàng" in result.clarification_prompt


def test_mutating_intent_missing_reason_requires_clarification():
    """Yêu cầu hủy đơn có mã đơn nhưng thiếu lý do -> Yêu cầu bổ sung lý do."""
    classifier = IntentClassifier()
    text = "Hủy đơn dev_ord_046 cho tôi."
    result = classifier.analyze(text, current_order_id="dev_ord_046")

    assert result.has_mutating_intent
    assert result.primary_intent == UserIntent.CANCEL
    assert result.requires_clarification
    assert "reason" in result.missing_fields
    assert "lý do" in result.clarification_prompt


def test_vague_input_requires_clarification():
    """Câu nói mập mờ 'Xử lý đơn giúp tôi' -> UNKNOWN và yêu cầu làm rõ."""
    classifier = IntentClassifier()
    result = classifier.analyze("Xử lý đơn giúp tôi", current_order_id="dev_ord_001")

    assert result.primary_intent == UserIntent.UNKNOWN
    assert result.requires_clarification
    assert "chưa rõ ràng" in result.clarification_prompt


def test_conflicting_mutating_intents():
    """Khách vừa yêu cầu hủy vừa yêu cầu hoàn tiền trong cùng một câu -> Yêu cầu làm rõ."""
    classifier = IntentClassifier()
    text = "Vừa hủy đơn dev_ord_050 vừa hoàn tiền ngay cho tôi."
    result = classifier.analyze(text, current_order_id="dev_ord_050")

    assert result.is_conflicting_mutating
    assert result.requires_clarification
    assert "cả hủy đơn và hoàn tiền" in result.clarification_prompt


@pytest.mark.anyio
async def test_intent_switch_supersedes_previous_quote():
    """Đổi ý định từ hủy sang hoàn tiền trên cùng đơn -> Vô hiệu hóa đề nghị hủy cũ."""
    session = AsyncMock()
    principal = make_mock_principal()

    context_manager = MagicMock(spec=ConversationContextManager)
    context_manager.resolve_order_context = AsyncMock(
        return_value=OrderResolutionResult(
            selected_order_id="dev_ord_066",
            order_switched=False,
        )
    )

    quote_service = MagicMock(spec=QuoteService)
    quote_service.supersede_quotes_on_intent_switch = AsyncMock(return_value=1)

    coordinator = MultiIntentCoordinator(
        context_manager=context_manager,
        quote_service=quote_service,
    )

    # Khách đổi ý: chuyển sang xin hoàn tiền vì giao quá trễ
    text = "Đơn dev_ord_066 trễ tám ngày, tôi xin hoàn tiền vì giao quá lâu."
    plan = await coordinator.coordinate(
        session=session,
        principal=principal,
        conversation_id="conv_001",
        user_text=text,
    )

    assert plan.mutating_action == UserIntent.REFUND
    assert plan.intent_switched
    assert plan.superseded_quote_count == 1

    # Kiểm tra gọi supersede_quotes_on_intent_switch với new_action_type='refund'
    quote_service.supersede_quotes_on_intent_switch.assert_awaited_once_with(
        session=session,
        principal_id=principal.principal_id,
        order_id="dev_ord_066",
        new_action_type="refund",
    )


@pytest.mark.anyio
async def test_multi_intent_coordinator_execution_plan():
    """Điều phối tách bạch: đọc thông tin mốc giao song song với chuẩn bị đề nghị hủy."""
    session = AsyncMock()
    principal = make_mock_principal()

    context_manager = MagicMock(spec=ConversationContextManager)
    context_manager.resolve_order_context = AsyncMock(
        return_value=OrderResolutionResult(
            selected_order_id="dev_ord_046",
            order_switched=False,
        )
    )

    quote_service = MagicMock(spec=QuoteService)
    quote_service.supersede_quotes_on_intent_switch = AsyncMock(return_value=0)

    coordinator = MultiIntentCoordinator(
        context_manager=context_manager,
        quote_service=quote_service,
    )

    text = "Tra cứu đơn dev_ord_046 và giúp tôi hủy đơn vì mua nhầm size."
    plan = await coordinator.coordinate(
        session=session,
        principal=principal,
        conversation_id="conv_001",
        user_text=text,
    )

    assert UserIntent.LOOKUP in plan.read_actions
    assert plan.mutating_action == UserIntent.CANCEL
    assert not plan.analysis.requires_clarification
    assert not plan.intent_switched


def test_greeting_and_identity_queries_are_general_intent():
    """Kiểm tra lời chào hỏi và câu hỏi định danh là GENERAL, không bắt bẻ làm rõ mập mờ."""
    classifier = IntentClassifier()

    for text in ["Xin chào", "Chào bạn", "Hello", "Bạn là ai", "Giới thiệu về bạn"]:
        result = classifier.analyze(text, current_order_id=None)
        assert result.primary_intent == UserIntent.GENERAL
        assert not result.requires_clarification
        assert result.clarification_prompt is None


def test_broad_policy_inquiry_requires_clarification():
    """Kiểm tra câu hỏi chính sách chung chung, không cụ thể chủ đề thì yêu cầu làm rõ."""
    classifier = IntentClassifier()

    broad_queries = [
        "Cho tôi biết về các chính sách",
        "Chính sách của shop là gì",
        "Có những chính sách nào",
        "Tôi muốn biết về các chính sách của sàn",
        "What are your policies",
    ]

    for q in broad_queries:
        result = classifier.analyze(q, current_order_id=None)
        assert result.primary_intent == UserIntent.POLICY_INQUIRY
        assert result.requires_clarification
        assert result.clarification_prompt is not None
        assert (
            "chính sách" in result.clarification_prompt.lower()
            or "policies" in result.clarification_prompt.lower()
        )


def test_specific_policy_inquiry_does_not_require_clarification():
    """Kiểm tra câu hỏi chính sách về chủ đề cụ thể (hủy, hoàn, giao trễ, hỏng) thì không bị chặn làm rõ."""
    classifier = IntentClassifier()

    specific_queries = [
        "Tôi muốn biết về chính sách hủy đơn hàng",
        "Quy định hoàn tiền của shop như thế nào?",
        "Chính sách bồi thường khi giao trễ là gì?",
        "Điều khoản AMZ-RET-STD-30D quy định gì?",
    ]

    for q in specific_queries:
        result = classifier.analyze(q, current_order_id=None)
        assert result.primary_intent == UserIntent.POLICY_INQUIRY
        assert not result.requires_clarification
        assert result.clarification_prompt is None


def test_delivery_timeline_queries_are_lookup():
    """Kiểm tra câu hỏi tiến độ/thời gian giao hàng là LOOKUP, không bị nhầm thành hỏi chính sách."""
    classifier = IntentClassifier()

    queries = [
        "Bao lâu nữa thì đơn hàng mới giao tới nơi",
        "Khi nào giao hàng?",
        "Bao lâu thì nhận được hàng?",
        "Bao giờ tới nơi?",
        "Đơn hàng của tôi đang ở đâu?",
    ]

    for q in queries:
        result = classifier.analyze(q, current_order_id="ord_shop_123")
        assert result.primary_intent == UserIntent.LOOKUP
        assert not result.requires_clarification
        assert result.clarification_prompt is None
