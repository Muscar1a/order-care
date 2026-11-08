"""Phân loại và điều phối nhiều ý định trong hội thoại — PRD FR-03."""

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from order_care.auth.guard import AccessGuard
from order_care.conversations.context import (
    ConversationContextManager,
    OrderResolutionResult,
)
from order_care.conversations.service import ConversationService
from order_care.db.models import Conversation, Principal
from order_care.quotes.service import QuoteService


class UserIntent(str, Enum):
    LOOKUP = "lookup"                  # Tra cứu đơn, mốc giao, mặt hàng
    POLICY_INQUIRY = "policy_inquiry"  # Hỏi chính sách, quy định, điều khoản
    LATE_DELIVERY = "late_delivery"    # Báo giao trễ, chậm đơn
    CANCEL = "cancel"                  # Yêu cầu hủy đơn
    REFUND = "refund"                  # Yêu cầu hoàn tiền
    ESCALATE = "escalate"              # Khiếu nại hàng lỗi, thiếu hàng, gặp nhân viên
    GENERAL = "general"                # Chào hỏi, giới thiệu, câu hỏi mở tổng quát
    UNKNOWN = "unknown"                # Ý định mập mờ, chưa rõ


@dataclass
class IntentAnalysisResult:
    """Kết quả phân tích ý định từ văn bản người dùng."""

    primary_intent: UserIntent
    secondary_intents: list[UserIntent] = field(default_factory=list)
    detected_intents: list[UserIntent] = field(default_factory=list)
    has_mutating_intent: bool = False
    requires_clarification: bool = False
    clarification_prompt: str | None = None
    missing_fields: list[str] = field(default_factory=list)
    detected_reason: str | None = None
    detected_order_id: str | None = None
    is_conflicting_mutating: bool = False


@dataclass
class MultiIntentExecutionPlan:
    """Kế hoạch điều phối các ý định đã phân tách."""

    order_resolution: OrderResolutionResult
    analysis: IntentAnalysisResult
    read_actions: list[UserIntent] = field(default_factory=list)
    mutating_action: UserIntent | None = None
    intent_switched: bool = False
    superseded_quote_count: int = 0


# Mẫu nhận diện từ khóa cho từng loại ý định
INTENT_PATTERNS = {
    UserIntent.POLICY_INQUIRY: [
        r"\b(điều\s+kiện|chính\s+sách|quy\s+định|quy\s+tắc|điều\s+khoản)\b",
        r"\b(thời\s+hạn|hạn\s+chót|deadline)\b",
        r"\b(bao\s+lâu|mất\s+bao\s+nhiêu\s+ngày)\b.*?\b(hủy|hoàn|trả|bảo\s*hành|khiếu\s*nại|xử\s*lý|duyệt|bồi\s*thường)\b",
        r"\b(có\s+được\s+(hủy|hoàn|đổi)|được\s+phép\s+không)\b",
        r"\b(polic(?:y|ies)|rules?|terms?|how\s+long\s+(to\s+cancel|to\s+refund)|can\s+i\s+(cancel|refund))\b",
        r"\bhow\s+long\b.*?\b(approval|take|cancel|refund|return|process)\b",
        r"\b(do\s+i\s+have\s+to\s+confirm)\b",
    ],
    UserIntent.LOOKUP: [
        r"\b(tra\s+cứu|xem|kiểm\s+tra|liệt\s+kê)\b.*?\b(đơn|mặt\s+hàng|trạng\s+thái|tiền\s+ship)\b",
        r"\b(khi\s+nào\s+giao|giao\s+khi\s+nào|ngày\s+giao|đang\s+ở\s+đâu|đã\s+giao\s+chưa)\b",
        r"\b(bao\s+lâu|mất\s+bao\s+lâu|bao\s+giờ|khi\s+nào|mấy\s+ngày)\b.*?\b(giao|tới|đến|nhận|về|ship)\b",
        r"\b(giao|tới|đến|nhận|về|ship)\b.*?\b(trong\s+bao\s+lâu|khi\s+nào|bao\s+giờ|tới\s+nơi)\b",
        r"\b(đơn\s+hàng|đơn|hàng)\b.*?\b(khi\s+nào|bao\s+lâu|bao\s+giờ|ở\s+đâu|tới\s+chưa|đến\s+đâu|tới\s+nơi)\b",
        r"\b(look\s*up|check|view|track|status|when\s+was.*?delivered|when\s+will.*?be\s+delivered|how\s+long.*?deliver|when.*?arrive)\b",
    ],
    UserIntent.LATE_DELIVERY: [
        r"\b(giao\s+trễ|giao\s+chậm|đơn\s+trễ|chậm\s+hàng|quá\s+hạn\s+giao)\b",
        r"\b(trễ\s+\d+\s+ngày|chưa\s+nhận\s+được\s+hàng)\b",
        r"\b(late\s+delivery|delay|delayed|overdue|due\s+in)\b",
    ],
    UserIntent.CANCEL: [
        r"\b(hủy\s+đơn|muốn\s+hủy|xin\s+hủy|yêu\s+cầu\s+hủy|hủy\s+giúp)\b",
        r"\b(cancel\s+order|cancellation|want\s+to\s+cancel)\b",
    ],
    UserIntent.REFUND: [
        r"\b(hoàn\s+tiền|xin\s+hoàn|đòi\s+tiền|trả\s+lại\s+tiền|lấy\s+lại\s+tiền)\b",
        r"\b(refund|money\s+back|get\s+refund)\b",
    ],
    UserIntent.ESCALATE: [
        r"\b(gặp\s+nhân\s+viên|chuyển\s+người|hỗ\s+trợ\s+viên)\b",
        r"\b(hàng\s+(lỗi|hỏng|vỡ|thiếu|sai)|đã\s+giao\s+nhưng\s+chưa\s+nhận)\b",
        r"\b(speak\s+to\s+agent|human|damaged|defective|missing\s+item)\b",
    ],
}

VAGUE_PATTERNS = [
    r"^(xử\s+lý\s+đơn(\s+hàng)?(\s+giúp\s+tôi)?[\.!\?]?)$",
    r"^(giải\s+quyết\s+vấn\s+đề(\s+này)?[\.!\?]?)$",
    r"^(hỗ\s+trợ\s+tôi(\s+với)?[\.!\?]?)$",
    r"^(handle\s+my\s+order[\.!\?]?)$",
    r"^(help\s+me[\.!\?]?)$",
]

REASON_PATTERNS = [
    r"(?:vì|do|bởi\s+vì|lý\s+do|tại)\s+([^\.,;!\?]+)",
    r"(?:mua\s+nhầm|đặt\s+nhầm|sai\s+kích\s+thước|không\s+thích)\b",
    r"(?:because|due\s+to|reason\s+is)\s+([^\.,;!\?]+)",
    r"(?:wrong\s+size|wrong\s+item|no\s+longer\s+needed)\b",
]


class IntentClassifier:
    """Phân loại và trích xuất các ý định trong câu nói của khách hàng."""

    SPECIFIC_POLICY_TOPIC_PATTERNS = [
        r"\b(hủy|cancel|cancellation)\b",
        r"\b(hoàn|trả\s*hàng|đổi\s*trả|refund|return)\b",
        r"\b(giao\s*trễ|giao\s*chậm|chậm|giao|vận\s*chuyển|phí\s*ship|ship|delivery|shipping|late)\b",
        r"\b(hỏng|lỗi|vỡ|thiếu|móp|méo|rách|damaged|defective|missing)\b",
        r"\b(thanh\s*toán|thẻ|credit|voucher|boleto|payment)\b",
        r"\b(xác\s*nhận|duyệt|approval|confirm)\b",
        r"\b(khiếu\s*nại|bồi\s*thường|đền|compensation)\b",
        r"\b(bảo\s*hành|warranty)\b",
        r"\b([A-Z]{3,4}-[A-Z0-9\-]+)\b",
    ]

    def is_policy_question_about(self, text: str, action_keyword: str) -> bool:
        """Kiểm tra câu hỏi có phải đang hỏi chính sách/điều kiện về hành động thay vì yêu cầu thực thi."""
        pat = (
            rf"\b(điều\s+kiện|chính\s+sách|quy\s+định|quy\s+tắc|bao\s+lâu)\b.*?\b{action_keyword}\b|"
            rf"\b{action_keyword}\b.*?\b(là\s+gì|như\s+thế\s+nào|được\s+không)\b|"
            rf"\b(policy|rules?|terms?|how\s+long|can\s+i)\b.*?\b{action_keyword}\b"
        )
        return bool(re.search(pat, text, re.IGNORECASE))

    def is_broad_policy_inquiry(self, text: str) -> bool:
        """Kiểm tra câu hỏi chính sách có mang tính tổng quát/chung chung, thiếu chủ đề cụ thể không."""
        text_lower = text.lower()
        has_explicit_policy_kw = bool(
            re.search(
                r"\b(chính\s*sách|quy\s*định|quy\s*tắc|điều\s*khoản|policy|policies|terms|rules)\b",
                text_lower,
                re.IGNORECASE,
            )
        )
        if not has_explicit_policy_kw:
            return False

        has_specific_topic = any(
            re.search(pat, text_lower, re.IGNORECASE)
            for pat in self.SPECIFIC_POLICY_TOPIC_PATTERNS
        )
        return not has_specific_topic

    def classify_intents(self, text: str) -> list[UserIntent]:
        """Xác định danh sách các ý định xuất hiện trong câu."""
        text_lower = text.lower()

        # Kiểm tra câu mập mờ
        if any(re.search(pat, text_lower.strip()) for pat in VAGUE_PATTERNS):
            return [UserIntent.UNKNOWN]

        detected = []

        is_policy = any(
            re.search(pat, text_lower)
            for pat in INTENT_PATTERNS[UserIntent.POLICY_INQUIRY]
        )
        is_policy_cancel = self.is_policy_question_about(
            text, "hủy"
        ) or self.is_policy_question_about(text, "cancel")
        is_policy_refund = self.is_policy_question_about(
            text, "hoàn"
        ) or self.is_policy_question_about(text, "refund")

        if is_policy or is_policy_cancel or is_policy_refund:
            detected.append(UserIntent.POLICY_INQUIRY)

        # Kiểm tra LOOKUP
        if any(
            re.search(pat, text_lower)
            for pat in INTENT_PATTERNS[UserIntent.LOOKUP]
        ):
            detected.append(UserIntent.LOOKUP)

        # Kiểm tra LATE_DELIVERY
        if any(
            re.search(pat, text_lower)
            for pat in INTENT_PATTERNS[UserIntent.LATE_DELIVERY]
        ):
            detected.append(UserIntent.LATE_DELIVERY)

        # Kiểm tra CANCEL (không phải câu hỏi chính sách thuần túy)
        if not is_policy_cancel:
            if any(
                re.search(pat, text_lower)
                for pat in INTENT_PATTERNS[UserIntent.CANCEL]
            ):
                detected.append(UserIntent.CANCEL)

        # Kiểm tra REFUND (không phải câu hỏi chính sách thuần túy)
        if not is_policy_refund:
            if any(
                re.search(pat, text_lower)
                for pat in INTENT_PATTERNS[UserIntent.REFUND]
            ):
                detected.append(UserIntent.REFUND)

        # Kiểm tra ESCALATE
        if any(
            re.search(pat, text_lower)
            for pat in INTENT_PATTERNS[UserIntent.ESCALATE]
        ):
            detected.append(UserIntent.ESCALATE)

        if not detected:
            return [UserIntent.GENERAL]

        return detected

    def extract_reason(self, text: str) -> str | None:
        """Trích xuất lý do được nêu trong câu (nếu có)."""
        for pat in REASON_PATTERNS:
            match = re.search(pat, text, re.IGNORECASE)
            if match:
                matched_str = match.group(0).strip()
                return matched_str
        return None

    def analyze(
        self,
        text: str,
        current_order_id: str | None = None,
    ) -> IntentAnalysisResult:
        """Phân tích toàn diện ý định, tách tác động và phát hiện thiếu dữ liệu."""
        detected = self.classify_intents(text)

        if UserIntent.UNKNOWN in detected:
            return IntentAnalysisResult(
                primary_intent=UserIntent.UNKNOWN,
                detected_intents=[UserIntent.UNKNOWN],
                requires_clarification=True,
                clarification_prompt=(
                    "Yêu cầu của bạn chưa rõ ràng. Bạn muốn tra cứu thông tin đơn, "
                    "hỏi chính sách, báo giao trễ, hay yêu cầu hủy/hoàn tiền?"
                ),
            )

        # Xác định ý định chính: ưu tiên các ý định có tác động (mutating)
        mutating_intents = [
            i for i in detected if i in (UserIntent.CANCEL, UserIntent.REFUND, UserIntent.ESCALATE)
        ]
        has_mutating = len(mutating_intents) > 0

        # Kiểm tra xung đột nếu khách vừa muốn hủy vừa muốn hoàn tiền
        is_conflicting_mutating = (
            UserIntent.CANCEL in detected and UserIntent.REFUND in detected
        )

        if mutating_intents:
            primary = mutating_intents[0]
            secondary = [i for i in detected if i != primary]
        else:
            primary = detected[0]
            secondary = detected[1:]

        reason = self.extract_reason(text)
        missing_fields = []
        requires_clarification = False
        clarification_prompt = None

        if is_conflicting_mutating:
            requires_clarification = True
            clarification_prompt = (
                "Bạn đang yêu cầu cả hủy đơn và hoàn tiền. Theo quy định, nếu đơn đủ "
                "điều kiện hủy và đã thanh toán, hệ thống sẽ tự động hoàn tiền sau khi "
                "được duyệt (POL-05, POL-07). Bạn có muốn tiếp tục gửi đề nghị hủy không?"
            )
        elif has_mutating:
            # Kiểm tra thiếu mã đơn
            if not current_order_id:
                missing_fields.append("order_id")

            # Kiểm tra thiếu lý do (yêu cầu nghiệp vụ PRD FR-08, FR-10)
            if not reason and primary in (UserIntent.CANCEL, UserIntent.REFUND):
                missing_fields.append("reason")

            if missing_fields:
                requires_clarification = True
                action_names = {
                    UserIntent.CANCEL: "hủy đơn hàng",
                    UserIntent.REFUND: "hoàn tiền",
                    UserIntent.ESCALATE: "chuyển nhân viên hỗ trợ",
                }
                action_str = action_names.get(primary, "xử lý yêu cầu")

                if "order_id" in missing_fields and "reason" in missing_fields:
                    clarification_prompt = (
                        f"Dạ, để tôi hỗ trợ {action_str} chu đáo nhất, Quý khách vui lòng cho tôi xin "
                        f"mã đơn hàng cụ thể và lý do yêu cầu (ví dụ: đổi ý, đặt nhầm sản phẩm, hoặc giao trễ...) ạ."
                    )
                elif "order_id" in missing_fields:
                    clarification_prompt = (
                        f"Dạ, để tôi hỗ trợ {action_str}, Quý khách vui lòng cung cấp mã đơn hàng cần xử lý giúp tôi nhé ạ."
                    )
                else:
                    clarification_prompt = (
                        f"Dạ, để tôi hỗ trợ {action_str} nhanh chóng, Quý khách có thể chia sẻ thêm lý do "
                        f"(ví dụ: muốn đổi ý, đặt nhầm sản phẩm, hoặc giao hàng quá lâu...) giúp tôi được không ạ?"
                    )
        elif (
            primary == UserIntent.POLICY_INQUIRY
            and not has_mutating
            and UserIntent.LOOKUP not in detected
            and self.is_broad_policy_inquiry(text)
        ):
            requires_clarification = True
            is_english = bool(
                re.search(r"\b(policy|policies|terms|rules)\b", text, re.IGNORECASE)
                and not re.search(
                    r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]",
                    text,
                    re.IGNORECASE,
                )
            )
            if is_english:
                clarification_prompt = (
                    "Order Care currently has policies covering:\n"
                    "• **Order Cancellation**: Eligibility and cut-off windows before shipping.\n"
                    "• **Returns & Refunds**: Refund timelines, amounts, and payment methods.\n"
                    "• **Late Delivery**: Delivery SLAs and late delivery compensation.\n"
                    "• **Damaged / Defective Items**: Evidence inspection and claims resolution.\n\n"
                    "Which specific policy topic would you like to know more about?"
                )
            else:
                clarification_prompt = (
                    "Dạ, Order Care hiện có các chính sách quy định chi tiết về:\n"
                    "• **Hủy đơn hàng**: Điều kiện và thời hạn hủy đơn khi đang xử lý.\n"
                    "• **Trả hàng & Hoàn tiền**: Thời hạn hoàn tiền, mức hoàn và các phương thức thanh toán.\n"
                    "• **Giao hàng trễ**: Cam kết thời gian phát hàng và quyền lợi bồi thường khi giao trễ.\n"
                    "• **Hàng lỗi / Hư hỏng**: Quy trình tiếp nhận bằng chứng và giải quyết sự cố sản phẩm.\n\n"
                    "Quý khách đang quan tâm hoặc muốn tìm hiểu chi tiết về chính sách nào để tôi hỗ trợ cụ thể ạ?"
                )

        return IntentAnalysisResult(
            primary_intent=primary,
            secondary_intents=secondary,
            detected_intents=detected,
            has_mutating_intent=has_mutating,
            requires_clarification=requires_clarification,
            clarification_prompt=clarification_prompt,
            missing_fields=missing_fields,
            detected_reason=reason,
            is_conflicting_mutating=is_conflicting_mutating,
        )


class MultiIntentCoordinator:
    """Điều phối thực thi nhiều ý định, tách đọc/ghi và vô hiệu hóa đề nghị cũ."""

    def __init__(
        self,
        classifier: IntentClassifier | None = None,
        context_manager: ConversationContextManager | None = None,
        quote_service: QuoteService | None = None,
    ):
        self.classifier = classifier or IntentClassifier()
        self.context_manager = context_manager or ConversationContextManager()
        self.quote_service = quote_service or QuoteService()

    async def coordinate(
        self,
        session: AsyncSession,
        principal: Principal,
        conversation_id: str,
        user_text: str,
    ) -> MultiIntentExecutionPlan:
        """Phân tích, giải quyết đơn hàng, tách ý định và vô hiệu hóa đề nghị cũ nếu đổi ý."""
        # 1. Xác định đơn hàng trong ngữ cảnh
        order_resolution = await self.context_manager.resolve_order_context(
            session=session,
            principal=principal,
            conversation_id=conversation_id,
            user_text=user_text,
        )

        active_order_id = order_resolution.selected_order_id

        # 2. Phân tích các ý định trong câu nói
        analysis = self.classifier.analyze(
            text=user_text,
            current_order_id=active_order_id,
        )
        analysis.detected_order_id = active_order_id

        # Nếu resolution yêu cầu làm rõ đơn hàng, gộp vào analysis
        if order_resolution.needs_clarification and not analysis.requires_clarification:
            analysis.requires_clarification = True
            analysis.clarification_prompt = order_resolution.clarification_message

        # 3. Tách hành động đọc và hành động có tác động
        read_actions = [
            i for i in analysis.detected_intents
            if i in (UserIntent.LOOKUP, UserIntent.POLICY_INQUIRY, UserIntent.LATE_DELIVERY)
        ]
        mutating_action = None
        if analysis.has_mutating_intent and not analysis.requires_clarification:
            mutating_action = analysis.primary_intent

        # 4. Kiểm tra đổi ý định (ví dụ trước đó có quote hủy, giờ sang hoàn tiền)
        intent_switched = False
        superseded_count = 0
        if mutating_action and active_order_id:
            action_type_str = mutating_action.value
            if action_type_str in ("cancel", "refund"):
                superseded_count = await self.quote_service.supersede_quotes_on_intent_switch(
                    session=session,
                    principal_id=principal.principal_id,
                    order_id=active_order_id,
                    new_action_type=action_type_str,
                )
                if superseded_count > 0:
                    intent_switched = True

        return MultiIntentExecutionPlan(
            order_resolution=order_resolution,
            analysis=analysis,
            read_actions=read_actions,
            mutating_action=mutating_action,
            intent_switched=intent_switched,
            superseded_quote_count=superseded_count,
        )
