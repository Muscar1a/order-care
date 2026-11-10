"""Quản lý ngữ cảnh hội thoại nhiều lượt và giải quyết tham chiếu đơn hàng — PRD FR-02."""

import re
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.auth.guard import AccessGuard, ResourceNotFoundError
from order_care.conversations.service import ConversationService
from order_care.db.models import Conversation, Order, Principal, Scenario
from order_care.llm.types import LLMMessage
from order_care.quotes.service import QuoteService


@dataclass
class OrderResolutionResult:
    """Kết quả xác định đơn hàng trong ngữ cảnh hội thoại."""

    selected_order_id: str | None = None
    order_switched: bool = False
    previous_order_id: str | None = None
    needs_clarification: bool = False
    clarification_message: str | None = None
    available_orders: list[str] = field(default_factory=list)


ANAPHORIC_PATTERNS = [
    r"\bđơn\s+(đó|này|vừa\s+rồi|trên|ấy|nọ)\b",
    r"\bkiện\s+hàng\s+(đó|này|vừa\s+rồi)\b",
    r"\b(nó|cái\s+đó)\b",
    r"\bthat\s+order\b",
    r"\bthis\s+order\b",
    r"\bthe\s+order\b",
    r"\bit\b",
]

GENERAL_ORDER_INQUIRY_PATTERNS = [
    r"\bđơn\s+(hàng\s+)?(của\s+tôi|tôi)\b",
    r"\bkiểm\s+tra\s+đơn\b",
    r"\btra\s+cứu\s+đơn\b",
    r"\bxem\s+đơn\b",
    r"\bmy\s+order\b",
    r"\bwhere\s+is\s+my\s+order\b",
    r"\bcheck\s+order\b",
]


class ConversationContextManager:
    """Quản lý ngữ cảnh, duy trì hội thoại nhiều lượt và cách ly phiên."""

    def __init__(
        self,
        conversation_service: ConversationService | None = None,
        quote_service: QuoteService | None = None,
        guard: AccessGuard | None = None,
    ):
        self.conversation_service = conversation_service or ConversationService()
        self.quote_service = quote_service or QuoteService()
        self.guard = guard or AccessGuard()

    async def get_customer_orders(
        self,
        session: AsyncSession,
        principal: Principal,
    ) -> list[str]:
        """Lấy danh sách mã đơn hàng thuộc quyền sở hữu của khách hàng."""
        if principal.role != "customer":
            return []
        customer_id = principal.customer_id_mapping or principal.principal_id
        stmt = (
            select(Order.order_id)
            .where(Order.customer_id == customer_id)
            .order_by(Order.order_purchase_timestamp.desc())
        )
        res = await session.execute(stmt)
        return list(res.scalars().all())

    def extract_order_id_from_text(
        self,
        text: str,
        known_orders: list[str],
    ) -> str | None:
        """Trích xuất mã đơn hàng từ văn bản nếu có khớp chính xác hoặc regex."""
        # 1. Khớp chính xác với đơn của khách
        for order_id in known_orders:
            if order_id.lower() in text.lower():
                return order_id

        # 2. Tìm mẫu định danh đơn (dev_ord_..., acceptance_ord_..., ord_...)
        patterns = [
            r"\b([a-zA-Z0-9]+[_-](?:ord|order)[a-zA-Z0-9_-]*)\b",
            r"\b((?:ord|order)[_-][a-zA-Z0-9_-]+)\b",
            r"\b([a-f0-9]{32})\b",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1)

        return None

    def is_anaphoric_reference(self, text: str) -> bool:
        """Kiểm tra câu nói có dùng đại từ chỉ định thay thế đơn hàng."""
        text_lower = text.lower()
        return any(re.search(pat, text_lower) for pat in ANAPHORIC_PATTERNS)

    def is_general_order_inquiry(self, text: str) -> bool:
        """Kiểm tra câu hỏi chung về đơn hàng mà không nêu mã."""
        text_lower = text.lower()
        return any(re.search(pat, text_lower) for pat in GENERAL_ORDER_INQUIRY_PATTERNS)

    async def resolve_order_context(
        self,
        session: AsyncSession,
        principal: Principal,
        conversation_id: str,
        user_text: str | None = None,
        requested_order_id: str | None = None,
    ) -> OrderResolutionResult:
        """
        Xác định đơn hàng trong lượt hội thoại hiện tại:
        - Hiểu 'đơn đó' trỏ vào selected_order_id.
        - Yêu cầu làm rõ khi khách có nhiều đơn và chưa chọn đơn.
        - Đổi đơn thì cập nhật selected_order_id và vô hiệu hóa quote của đơn cũ.
        - Chặn hoàn toàn truy cập đơn ngoài quyền.
        """
        conversation = await self.guard.get_accessible_conversation(
            session, principal, conversation_id
        )
        customer_orders = await self.get_customer_orders(session, principal)
        detected_order_id = requested_order_id

        if not detected_order_id and user_text:
            detected_order_id = self.extract_order_id_from_text(
                user_text, customer_orders
            )

        # 1. Khách hàng nêu mã đơn cụ thể hoặc yêu cầu chọn đơn
        if detected_order_id:
            try:
                await self.guard.get_accessible_order(session, principal, detected_order_id)
            except ResourceNotFoundError:
                return OrderResolutionResult(
                    selected_order_id=None,
                    needs_clarification=True,
                    clarification_message=f"Hệ thống không tìm thấy đơn hàng '{detected_order_id}' thuộc tài khoản của Quý khách. Quý khách vui lòng kiểm tra lại mã đơn.",
                    available_orders=customer_orders,
                )

            old_order_id = conversation.selected_order_id
            order_switched = False
            if old_order_id and old_order_id != detected_order_id:
                order_switched = True
                await self.quote_service.supersede_quotes_for_order(
                    session, principal.principal_id, old_order_id
                )

            conversation.selected_order_id = detected_order_id
            await session.flush()

            return OrderResolutionResult(
                selected_order_id=detected_order_id,
                order_switched=order_switched,
                previous_order_id=old_order_id if order_switched else None,
                available_orders=customer_orders,
            )

        # 2. Khách dùng đại từ chỉ định ('đơn đó', 'that order')
        if user_text and self.is_anaphoric_reference(user_text):
            if conversation.selected_order_id:
                return OrderResolutionResult(
                    selected_order_id=conversation.selected_order_id,
                    available_orders=customer_orders,
                )
            # Chưa chọn đơn mà dùng 'đơn đó'
            if len(customer_orders) > 1:
                return OrderResolutionResult(
                    selected_order_id=None,
                    needs_clarification=True,
                    clarification_message=(
                        "Dạ, tôi thấy Quý khách có nhiều đơn hàng. Quý khách vui lòng cho tôi biết cụ thể mã đơn "
                        f"Quý khách đang nhắc đến ({', '.join(customer_orders[:5])}) giúp tôi nhé ạ."
                    ),
                    available_orders=customer_orders,
                )
            elif len(customer_orders) == 1:
                single_order = customer_orders[0]
                conversation.selected_order_id = single_order
                await session.flush()
                return OrderResolutionResult(
                    selected_order_id=single_order,
                    available_orders=customer_orders,
                )
            else:
                return OrderResolutionResult(
                    selected_order_id=None,
                    needs_clarification=True,
                    clarification_message="Bạn hiện chưa có đơn hàng nào trong hệ thống.",
                    available_orders=[],
                )

        # 3. Khách hỏi chung về đơn hàng mà chưa chọn đơn
        if (
            user_text
            and self.is_general_order_inquiry(user_text)
            and not conversation.selected_order_id
        ):
            if len(customer_orders) > 1:
                return OrderResolutionResult(
                    selected_order_id=None,
                    needs_clarification=True,
                    clarification_message=(
                        "Dạ, tôi thấy Quý khách có nhiều đơn hàng. Quý khách vui lòng chọn mã đơn cần hỗ trợ: "
                        f"{', '.join(customer_orders[:5])} giúp tôi nhé ạ."
                    ),
                    available_orders=customer_orders,
                )
            elif len(customer_orders) == 1:
                single_order = customer_orders[0]
                conversation.selected_order_id = single_order
                await session.flush()
                return OrderResolutionResult(
                    selected_order_id=single_order,
                    available_orders=customer_orders,
                )
            else:
                return OrderResolutionResult(
                    selected_order_id=None,
                    needs_clarification=True,
                    clarification_message="Bạn hiện chưa có đơn hàng nào trong hệ thống.",
                    available_orders=[],
                )

        # 4. Giữ nguyên đơn đã chọn
        return OrderResolutionResult(
            selected_order_id=conversation.selected_order_id,
            available_orders=customer_orders,
        )

    async def switch_selected_order(
        self,
        session: AsyncSession,
        principal: Principal,
        conversation_id: str,
        new_order_id: str | None,
    ) -> Conversation:
        """Chuyển đổi đơn hàng đang chọn của phiên và vô hiệu hóa đề nghị cũ."""
        return await self.conversation_service.set_selected_order(
            session=session,
            principal=principal,
            conversation_id=conversation_id,
            order_id=new_order_id,
        )

    async def build_llm_messages(
        self,
        session: AsyncSession,
        principal: Principal,
        conversation_id: str,
        current_turn_text: str | None = None,
        system_instruction: str | None = None,
        limit: int | None = None,
    ) -> list[LLMMessage]:
        """
        Xây dựng danh sách thông điệp hội thoại gửi tới mô hình.
        Cách ly phiên: chỉ lấy tin nhắn của đúng conversation_id thuộc principal.
        """
        conversation = await self.guard.get_accessible_conversation(
            session, principal, conversation_id
        )

        history = await self.conversation_service.get_history(
            session, principal, conversation_id, limit=limit
        )

        llm_messages: list[LLMMessage] = []

        default_sys = (
            "Bạn là trợ lý hỗ trợ đơn hàng của Order Care. "
            "Chỉ hỗ trợ dựa trên dữ liệu thật của đơn hàng và điều khoản chính sách. "
            "Không suy đoán. Mọi thao tác tài chính đều được con người duyệt."
        )
        sys_content = system_instruction or default_sys
        context_headers = [sys_content]

        if conversation.selected_order_id:
            context_headers.append(
                f"[Ngữ cảnh hiện tại: Mã đơn đang chọn là '{conversation.selected_order_id}']"
            )
        else:
            context_headers.append(
                "[Ngữ cảnh hiện tại: Chưa có đơn hàng nào được chọn]"
            )

        if conversation.scenario_id:
            scenario = await session.get(Scenario, conversation.scenario_id)
            if scenario and scenario.business_time:
                context_headers.append(
                    f"[Thời điểm nghiệp vụ mô phỏng: {scenario.business_time}]"
                )

        llm_messages.append(
            LLMMessage(role="system", content="\n".join(context_headers))
        )

        for msg in history:
            if msg.sender_role == "customer":
                llm_messages.append(LLMMessage(role="user", content=msg.content))
            elif msg.sender_role == "assistant":
                llm_messages.append(LLMMessage(role="assistant", content=msg.content))
            elif msg.sender_role == "system":
                llm_messages.append(LLMMessage(role="system", content=msg.content))

        if current_turn_text:
            llm_messages.append(LLMMessage(role="user", content=current_turn_text))

        return llm_messages
