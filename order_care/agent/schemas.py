"""Agent data transfer objects and turn limit constants — PRD §11.2, FR-18."""

from dataclasses import dataclass, field
from typing import Any

# PRD §11.2, FR-18: Các giới hạn cứng trong một lượt
MAX_MODEL_CALLS_PER_TURN = 6
MAX_TOOL_CALLS_PER_TURN = 8
MAX_TURN_TIMEOUT_SECONDS = 30.0
MAX_INPUT_TOKENS_PER_TURN = 12_000
MAX_OUTPUT_TOKENS_PER_TURN = 2_000
MAX_USER_MESSAGE_CHARS = 4_000
MAX_TRANSIENT_RETRIES = 1


@dataclass
class TurnExecutionAudit:
    """Bản ghi kiểm toán và số liệu một lượt hội thoại — FR-20, NFR-06, NFR-09."""

    trace_id: str
    conversation_id: str
    turn_id: str
    model_calls: int = 0
    tool_calls: int = 0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    duration_seconds: float = 0.0
    tools_invoked: list[str] = field(default_factory=list)
    error_codes: list[str] = field(default_factory=list)
    status: str = "success"

    def to_safe_dict(self) -> dict[str, Any]:
        """Xuất thông tin kiểm toán không chứa bí mật hay suy luận nội bộ."""
        return {
            "trace_id": self.trace_id,
            "conversation_id": self.conversation_id,
            "turn_id": self.turn_id,
            "model_calls": self.model_calls,
            "tool_calls": self.tool_calls,
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "duration_seconds": round(self.duration_seconds, 3),
            "tools_invoked": self.tools_invoked,
            "error_codes": self.error_codes,
            "status": self.status,
        }


@dataclass
class AgentTurnResult:
    """Kết quả hoàn chỉnh của một lượt hội thoại tác tử."""

    content: str
    trace_id: str
    audit: TurnExecutionAudit
    tool_calls_made: list[dict[str, Any]] = field(default_factory=list)
    clarification_prompt: str | None = None
    grounding_warning: str | None = None
    thought: str | None = None
