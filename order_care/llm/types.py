from dataclasses import dataclass, field
from typing import Any, Literal


class LLMError(Exception):
    """Lỗi cơ sở cho các thao tác gọi mô hình."""

    def __init__(self, message: str, code: str = "llm_error", retryable: bool = False):
        super().__init__(message)
        self.message = message
        self.code = code
        self.retryable = retryable


class MissingAPIKeyError(LLMError):
    """Ngoại lệ khi thiếu khóa API của nhà cung cấp đã chọn."""

    def __init__(self, provider: str):
        super().__init__(
            message=f"Thiếu khóa API cho nhà cung cấp: {provider}.",
            code="missing_api_key",
            retryable=False,
        )


class BudgetExceededError(LLMError):
    """Ngoại lệ khi chi phí vượt quá ngân sách cho phép."""

    def __init__(self, current_spend: float, max_budget: float):
        super().__init__(
            message=(
                f"Chi phí {current_spend:.4f} USD vượt quá "
                f"ngân sách tối đa {max_budget:.2f} USD."
            ),
            code="budget_exceeded",
            retryable=False,
        )


class RateLimitExceededError(LLMError):
    """Ngoại lệ khi chạm giới hạn tần suất gọi của nhà cung cấp."""

    def __init__(self, provider: str, details: str = ""):
        super().__init__(
            message=f"Nhà cung cấp {provider} vượt quá hạn mức gọi. {details}".strip(),
            code="rate_limit_exceeded",
            retryable=True,
        )


class ProviderUnavailableError(LLMError):
    """Ngoại lệ khi dịch vụ mô hình tạm thời không khả dụng hoặc lỗi mạng."""

    def __init__(self, provider: str, details: str = ""):
        super().__init__(
            message=f"Dịch vụ mô hình {provider} không phản hồi: {details}".strip(),
            code="provider_unavailable",
            retryable=True,
        )


@dataclass
class ToolCall:
    """Yêu cầu gọi công cụ do mô hình sinh ra."""

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMMessage:
    """Tin nhắn trao đổi giữa người dùng, tác tử và công cụ."""

    role: Literal["system", "user", "assistant", "tool"]
    content: str | None = None
    thought: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None
    name: str | None = None


@dataclass
class ToolDefinition:
    """Định nghĩa công cụ để mô hình chọn lựa."""

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass
class TokenUsage:
    """Số lượng đơn vị văn bản đã xử lý."""

    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass
class LLMResponse:
    """Kết quả hoàn thành của một lần gọi mô hình."""

    content: str | None = None
    thought: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: TokenUsage = field(default_factory=TokenUsage)
    estimated_cost_usd: float = 0.0
    model: str = ""
    finish_reason: str = "stop"
