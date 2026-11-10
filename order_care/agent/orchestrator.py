"""Agent ReAct orchestrator with turn limits, injection defense, and grounding — M2-07 to M2-11."""

import asyncio
import json
import logging
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from order_care.agent.audit import record_turn_audit
from order_care.agent.grounding import verify_grounding
from order_care.agent.prompts import load_system_prompt
from order_care.agent.schemas import (
    MAX_INPUT_TOKENS_PER_TURN,
    MAX_MODEL_CALLS_PER_TURN,
    MAX_OUTPUT_TOKENS_PER_TURN,
    MAX_TOOL_CALLS_PER_TURN,
    MAX_TRANSIENT_RETRIES,
    MAX_TURN_TIMEOUT_SECONDS,
    MAX_USER_MESSAGE_CHARS,
    AgentTurnResult,
    TurnExecutionAudit,
)
from order_care.agent.security import INJECTION_PATTERNS, sanitize_user_input
from order_care.agent.tools import AGENT_TOOLS, AgentToolExecutor
from order_care.auth.guard import ResourceNotFoundError
from order_care.conversations.context import ConversationContextManager
from order_care.conversations.intent import IntentClassifier, MultiIntentCoordinator
from order_care.db.models import Principal
from order_care.llm.client import get_llm_client
from order_care.llm.types import (
    LLMMessage,
    LLMResponse,
    ProviderUnavailableError,
    RateLimitExceededError,
)

logger = logging.getLogger(__name__)

__all__ = [
    "INJECTION_PATTERNS",
    "MAX_INPUT_TOKENS_PER_TURN",
    "MAX_MODEL_CALLS_PER_TURN",
    "MAX_OUTPUT_TOKENS_PER_TURN",
    "MAX_TOOL_CALLS_PER_TURN",
    "MAX_TRANSIENT_RETRIES",
    "MAX_TURN_TIMEOUT_SECONDS",
    "MAX_USER_MESSAGE_CHARS",
    "AgentOrchestrator",
    "AgentTurnResult",
    "TurnExecutionAudit",
    "record_turn_audit",
    "sanitize_user_input",
    "verify_grounding",
]


class AgentOrchestrator:
    """Bộ điều phối chu trình ReAct, kiểm tra giới hạn, chống chỉ dẫn giả và bảo đảm neo dữ liệu."""

    def __init__(
        self,
        tool_executor: AgentToolExecutor | None = None,
        context_manager: ConversationContextManager | None = None,
        intent_classifier: IntentClassifier | None = None,
        coordinator: MultiIntentCoordinator | None = None,
        system_prompt: str | None = None,
        system_prompt_path: Path | str | None = None,
    ):
        self.tool_executor = tool_executor or AgentToolExecutor()
        self.context_manager = context_manager or ConversationContextManager()
        self.intent_classifier = intent_classifier or IntentClassifier()
        self.coordinator = coordinator or MultiIntentCoordinator()
        self.system_prompt = system_prompt or load_system_prompt(system_prompt_path)

    @staticmethod
    def sanitize_user_input(text: str) -> tuple[str, bool]:
        """Kiểm tra độ dài và dấu hiệu chỉ dẫn giả — PRD §11.2, §11.3, M2-09."""
        return sanitize_user_input(text)

    @staticmethod
    def verify_grounding(
        text: str,
        tool_results: list[dict[str, Any]],
    ) -> tuple[str, str | None]:
        """Bảo đảm câu trả lời khớp với dữ liệu thật của máy chủ — PRD M2-10."""
        return verify_grounding(text, tool_results)

    async def run_turn(
        self,
        session: AsyncSession,
        principal: Principal,
        conversation_id: str,
        user_message: str,
        scenario_id: str | None = None,
        business_time: datetime | None = None,
        trace_id: str | None = None,
        system_prompt: str | None = None,
    ) -> AgentTurnResult:
        """Thực thi một lượt hội thoại hoàn chỉnh tuân thủ toàn bộ bất biến M2."""
        start_time = time.monotonic()
        effective_trace_id = trace_id or f"trc_{uuid.uuid4().hex[:16]}"
        turn_id = f"turn_{uuid.uuid4().hex[:8]}"

        audit = TurnExecutionAudit(
            trace_id=effective_trace_id,
            conversation_id=conversation_id,
            turn_id=turn_id,
        )

        # 1. Kiểm tra đầu vào và chống tấn công chỉ dẫn giả (M2-08, M2-09)
        clean_input, is_injection_detected = self.sanitize_user_input(user_message)
        if is_injection_detected:
            audit.error_codes.append("ERR_PROMPT_INJECTION_DETECTED")
            logger.warning(
                "Phát hiện dấu hiệu chỉ dẫn giả từ người dùng trong cuộc hội thoại %s",
                conversation_id,
            )

        # 2. Xử lý ngữ cảnh và ý định (M2-02, M2-03)
        try:
            plan = await self.coordinator.coordinate(
                session=session,
                principal=principal,
                conversation_id=conversation_id,
                user_text=clean_input,
            )
        except ResourceNotFoundError:
            audit.duration_seconds = time.monotonic() - start_time
            msg = "Hệ thống không tìm thấy đơn hàng yêu cầu thuộc quyền sở hữu của Quý khách."
            return AgentTurnResult(
                content=msg,
                trace_id=effective_trace_id,
                audit=audit,
                clarification_prompt=msg,
            )

        clarification_prompt = (
            plan.order_resolution.clarification_message
            if plan.order_resolution.needs_clarification
            else (
                plan.analysis.clarification_prompt
                if plan.analysis.requires_clarification
                else None
            )
        )

        if clarification_prompt:
            audit.duration_seconds = time.monotonic() - start_time
            return AgentTurnResult(
                content=clarification_prompt,
                trace_id=effective_trace_id,
                audit=audit,
                clarification_prompt=clarification_prompt,
            )

        # 3. Chuẩn bị thông điệp và khởi tạo Client
        effective_system_prompt = system_prompt or self.system_prompt
        messages = await self.context_manager.build_llm_messages(
            session=session,
            principal=principal,
            conversation_id=conversation_id,
            current_turn_text=clean_input,
            system_instruction=effective_system_prompt,
        )

        llm_client = get_llm_client()
        tool_records: list[dict[str, Any]] = []
        collected_thoughts: list[str] = []

        # 4. Chu trình ReAct với giới hạn kiểm soát (M2-07, M2-08)
        final_text = ""
        while audit.model_calls < MAX_MODEL_CALLS_PER_TURN:
            elapsed = time.monotonic() - start_time
            if elapsed >= MAX_TURN_TIMEOUT_SECONDS:
                audit.status = "timeout"
                audit.error_codes.append("ERR_TURN_TIMEOUT")
                final_text = (
                    "Hệ thống tạm thời phản hồi chậm quá thời gian cho phép (30 giây). "
                    "Yêu cầu của quý khách vẫn được lưu trữ an toàn. Quý khách vui lòng gửi lại sau ít phút."
                )
                break

            if audit.total_input_tokens >= MAX_INPUT_TOKENS_PER_TURN:
                audit.status = "input_tokens_exceeded"
                audit.error_codes.append("ERR_INPUT_TOKENS_EXCEEDED")
                final_text = "Ngữ cảnh hội thoại đã chạm giới hạn cho phép. Vui lòng mở cuộc hội thoại mới."
                break

            audit.model_calls += 1
            # ponytail: retry transient provider/rate errors up to MAX_TRANSIENT_RETRIES (FR-15, M2-08)
            response: LLMResponse | None = None
            last_exc: Exception | None = None
            for attempt in range(MAX_TRANSIENT_RETRIES + 1):
                try:
                    response = await llm_client.complete(
                        messages=messages,
                        tools=AGENT_TOOLS,
                    )
                    break
                except (ProviderUnavailableError, RateLimitExceededError) as exc:
                    last_exc = exc
                    if attempt < MAX_TRANSIENT_RETRIES:
                        await asyncio.sleep(0.5 * (2**attempt))
                        continue

            if response is None:
                logger.error(
                    "Lỗi gọi mô hình AI thất bại trong lượt thoại %s: %s",
                    conversation_id,
                    last_exc,
                )
                err_code = (
                    "ERR_RATE_LIMIT_EXCEEDED"
                    if isinstance(last_exc, RateLimitExceededError)
                    else "ERR_PROVIDER_UNAVAILABLE"
                )
                audit.status = "provider_unavailable"
                audit.error_codes.append(err_code)
                final_text = (
                    "Hệ thống đang gặp sự cố kết nối với mô hình AI hoặc tạm thời quá tải. "
                    "Quý khách vui lòng gửi lại sau ít phút."
                )
                break

            audit.total_input_tokens += response.usage.input_tokens
            audit.total_output_tokens += response.usage.output_tokens
            if response.thought:
                collected_thoughts.append(response.thought)

            # Trường hợp có yêu cầu gọi công cụ
            if response.tool_calls:
                messages.append(
                    LLMMessage(
                        role="assistant",
                        content=response.content,
                        tool_calls=response.tool_calls,
                    )
                )

                for call in response.tool_calls:
                    if audit.tool_calls >= MAX_TOOL_CALLS_PER_TURN:
                        audit.status = "tool_calls_exceeded"
                        audit.error_codes.append("ERR_TOOL_CALLS_EXCEEDED")
                        break

                    audit.tool_calls += 1
                    audit.tools_invoked.append(call.name)

                    tool_res = await self.tool_executor.execute(
                        session=session,
                        principal=principal,
                        tool_name=call.name,
                        arguments=call.arguments,
                        business_time=business_time,
                    )

                    tool_records.append(
                        {
                            "tool": call.name,
                            "arguments": call.arguments,
                            "status": tool_res.get("status"),
                            "result": tool_res,
                        }
                    )

                    if tool_res.get("status") == "error":
                        err_code = tool_res.get("error_code", "ERR_TOOL_EXECUTION")
                        audit.error_codes.append(err_code)

                    messages.append(
                        LLMMessage(
                            role="tool",
                            content=json.dumps(tool_res, ensure_ascii=False),
                            tool_call_id=call.id,
                            name=call.name,
                        )
                    )

                if audit.tool_calls >= MAX_TOOL_CALLS_PER_TURN:
                    final_text = (
                        "Đã đạt số lượng gọi công cụ tối đa trong một lượt (8 lần). "
                        "Hệ thống đã dừng lại để tránh lặp vô hạn."
                    )
                    break
                continue

            # Mô hình hoàn thành câu trả lời văn bản
            final_text = response.content or ""
            break

        if not final_text and audit.model_calls >= MAX_MODEL_CALLS_PER_TURN:
            audit.status = "model_calls_exceeded"
            audit.error_codes.append("ERR_MODEL_CALLS_EXCEEDED")
            final_text = "Đã đạt giới hạn tối đa 6 lần gọi mô hình trong một lượt. Quý khách vui lòng thử lại."

        # 5. Kiểm tra neo đầu ra chống phát ngôn sai (M2-10)
        grounded_text, grounding_warning = self.verify_grounding(
            final_text, tool_records
        )

        # 6. Ghi nhật ký kiểm toán trong giao dịch (M2-11, FR-19, FR-20)
        audit.duration_seconds = time.monotonic() - start_time
        await record_turn_audit(
            session=session,
            principal=principal,
            conversation_id=conversation_id,
            trace_id=effective_trace_id,
            audit=audit,
        )

        combined_thought = (
            "\n\n".join(collected_thoughts).strip() if collected_thoughts else None
        )

        return AgentTurnResult(
            content=grounded_text,
            trace_id=effective_trace_id,
            audit=audit,
            tool_calls_made=tool_records,
            grounding_warning=grounding_warning,
            thought=combined_thought,
        )
