"""Client gọi mô hình ngôn ngữ với bộ theo dõi ngân sách và xử lý lỗi."""

import asyncio
import json
import logging
import os
import re
import uuid
from abc import ABC, abstractmethod
from typing import Any

import httpx

from order_care.llm.config import LLMSettings, llm_settings
from order_care.llm.types import (
    BudgetExceededError,
    LLMMessage,
    LLMResponse,
    MissingAPIKeyError,
    ProviderUnavailableError,
    RateLimitExceededError,
    TokenUsage,
    ToolCall,
    ToolDefinition,
)


# ponytail: clean regex thought extraction supporting string or mock reasoning
def extract_and_clean_thoughts(
    text: str | None,
    thought: Any = None,
) -> tuple[str | None, str | Any]:
    """Tách riêng quá trình suy luận (thought/reasoning) khỏi nội dung câu trả lời cuối."""
    if not text:
        return None, thought.strip() if isinstance(thought, str) else thought

    matches = re.findall(
        r"<(?:think|thought)>(.*?)</(?:think|thought)>",
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )
    cleaned = (
        re.sub(
            r"<(?:think|thought)>.*?</(?:think|thought)>",
            "",
            text,
            flags=re.DOTALL | re.IGNORECASE,
        ).strip()
        or None
    )
    tag_thought = "\n\n".join(m.strip() for m in matches if m.strip())
    if not tag_thought:
        return cleaned, thought
    if thought:
        return cleaned, f"{thought}\n\n{tag_thought}".strip()
    return cleaned, tag_thought


class BaseLLMClient(ABC):
    """Lớp cơ sở cho các client tương tác với mô hình ngôn ngữ."""

    def __init__(self, settings: LLMSettings | None = None):
        self.settings = settings or llm_settings

    @abstractmethod
    async def complete(
        self,
        messages: list[LLMMessage],
        tools: list[ToolDefinition] | None = None,
    ) -> LLMResponse:
        """Gửi ngữ cảnh hội thoại và danh sách công cụ tới mô hình."""
        raise NotImplementedError

    def estimate_cost(
        self,
        input_tokens: int,
        output_tokens: int,
        model: str,
    ) -> float:
        """Tính chi phí ước tính dựa trên đơn giá của mô hình."""
        if "gemma" in model.lower():
            return 0.0
        return round((input_tokens * 0.10 + output_tokens * 0.50) / 1_000_000, 6)

    def check_budget(self, estimated_additional_cost: float = 0.0) -> None:
        """Kiểm tra tổng chi phí hiện tại trước khi gọi API có phí."""
        projected = self.settings.current_spend_usd + estimated_additional_cost
        if projected > self.settings.max_budget_usd:
            raise BudgetExceededError(
                current_spend=projected,
                max_budget=self.settings.max_budget_usd,
            )

    def record_spend(self, cost_usd: float) -> None:
        """Ghi nhận chi phí thực tế đã sử dụng."""
        self.settings.current_spend_usd = round(
            self.settings.current_spend_usd + cost_usd, 6
        )


class GoogleGenAIClient(BaseLLMClient):
    """Client kết nối Google AI Studio sử dụng thư viện google-genai."""

    def __init__(self, settings: LLMSettings | None = None):
        super().__init__(settings)
        if not self.settings.google_api_key:
            raise MissingAPIKeyError("google")

        from google import genai

        self.client = genai.Client(api_key=self.settings.google_api_key)

    async def complete(
        self,
        messages: list[LLMMessage],
        tools: list[ToolDefinition] | None = None,
    ) -> LLMResponse:
        self.check_budget()
        from google.genai import types

        system_instruction = None
        contents: list[types.Content] = []

        for msg in messages:
            if msg.role == "system":
                system_instruction = msg.content
            elif msg.role == "user":
                contents.append(
                    types.Content(
                        role="user",
                        parts=[types.Part.from_text(text=msg.content or "")],
                    )
                )
            elif msg.role == "assistant":
                parts: list[types.Part] = []
                if msg.content:
                    parts.append(types.Part.from_text(text=msg.content))
                for tc in msg.tool_calls:
                    parts.append(
                        types.Part.from_function_call(
                            name=tc.name,
                            args=tc.arguments,
                        )
                    )
                contents.append(types.Content(role="model", parts=parts))
            elif msg.role == "tool":
                response_payload = {"result": msg.content or ""}
                contents.append(
                    types.Content(
                        role="user",
                        parts=[
                            types.Part.from_function_response(
                                name=msg.name or "tool_result",
                                response=response_payload,
                            )
                        ],
                    )
                )

        tool_declarations = None
        if tools:
            funcs = [
                types.FunctionDeclaration(
                    name=t.name,
                    description=t.description,
                    parameters_json_schema=t.parameters,
                )
                for t in tools
            ]
            tool_declarations = [types.Tool(function_declarations=funcs)]

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=tool_declarations,
            temperature=0.0,
        )

        try:
            raw_res = await self.client.aio.models.generate_content(
                model=self.settings.google_model,
                contents=contents,
                config=config,
            )
        except Exception as exc:
            err_str = str(exc).lower()
            if "rate limit" in err_str or "quota" in err_str or "429" in err_str:
                raise RateLimitExceededError("google", str(exc)) from exc
            raise ProviderUnavailableError("google", str(exc)) from exc

        tool_calls: list[ToolCall] = []
        text_content: str | None = None
        thought_content: str | None = None

        if raw_res.candidates and raw_res.candidates[0].content:
            parts = raw_res.candidates[0].content.parts or []
            for part in parts:
                if getattr(part, "thought", None) is True:
                    thought_content = (thought_content or "") + (part.text or "")
                elif part.text:
                    text_content = (text_content or "") + part.text
                if part.function_call and part.function_call.name:
                    call_id = f"call_{uuid.uuid4().hex[:8]}"
                    tool_calls.append(
                        ToolCall(
                            id=call_id,
                            name=part.function_call.name,
                            arguments=dict(part.function_call.args or {}),
                        )
                    )

        clean_content, final_thought = extract_and_clean_thoughts(
            text_content, thought_content
        )

        in_tokens = 0
        out_tokens = 0
        if raw_res.usage_metadata:
            in_tokens = raw_res.usage_metadata.prompt_token_count or 0
            out_tokens = raw_res.usage_metadata.candidates_token_count or 0

        cost = self.estimate_cost(in_tokens, out_tokens, self.settings.google_model)
        self.record_spend(cost)

        return LLMResponse(
            content=clean_content,
            thought=final_thought,
            tool_calls=tool_calls,
            usage=TokenUsage(input_tokens=in_tokens, output_tokens=out_tokens),
            estimated_cost_usd=cost,
            model=self.settings.google_model,
        )


logger = logging.getLogger(__name__)

# Tập hợp lưu trữ các mô hình không hỗ trợ cơ chế tùy chỉnh temperature
_unsupported_temperature_models: set[str] = set()
_shared_openai_clients: dict[int, httpx.AsyncClient] = {}


def get_shared_openai_client(timeout_seconds: float = 30.0) -> httpx.AsyncClient:
    """Trả về phiên HTTP dùng chung hỗ trợ Keep-Alive kết nối tới OpenAI API."""
    try:
        loop = asyncio.get_running_loop()
        loop_id = id(loop)
    except RuntimeError:
        loop_id = 0

    client = _shared_openai_clients.get(loop_id)
    if client is None or client.is_closed:
        client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds, connect=10.0),
            limits=httpx.Limits(
                max_keepalive_connections=5,
                max_connections=15,
                keepalive_expiry=60.0,
            ),
        )
        _shared_openai_clients[loop_id] = client
    return client


async def close_shared_openai_client() -> None:
    """Đóng toàn bộ phiên OpenAI HTTP khi tắt ứng dụng."""
    for client in list(_shared_openai_clients.values()):
        if not client.is_closed:
            await client.aclose()
    _shared_openai_clients.clear()


class OpenAIClient(BaseLLMClient):
    """Client kết nối OpenAI API (hoặc dịch vụ tương thích) sử dụng httpx."""

    def __init__(self, settings: LLMSettings | None = None):
        super().__init__(settings)
        self.api_key = (
            self.settings.openai_api_key
            or os.getenv("OPENAI_KEY")
            or os.getenv("OPENAI_API_KEY")
            or os.getenv("openai_key")
            or os.getenv("openai_api_key")
            or os.getenv("OPENAI_Key")
        )
        if not self.api_key:
            raise MissingAPIKeyError("openai")

        self.base_url = (
            self.settings.openai_base_url
            or os.getenv("OPENAI_BASE_URL")
            or "https://api.openai.com/v1"
        ).rstrip("/")
        self.model = self.settings.openai_model or "gpt-5-nano"

    async def complete(
        self,
        messages: list[LLMMessage],
        tools: list[ToolDefinition] | None = None,
    ) -> LLMResponse:
        self.check_budget()

        formatted_messages: list[dict[str, Any]] = []
        for msg in messages:
            if msg.role == "system":
                formatted_messages.append(
                    {
                        "role": "system",
                        "content": msg.content or "",
                    }
                )
            elif msg.role == "user":
                formatted_messages.append(
                    {
                        "role": "user",
                        "content": msg.content or "",
                    }
                )
            elif msg.role == "assistant":
                item: dict[str, Any] = {
                    "role": "assistant",
                    "content": msg.content or None,
                }
                if msg.tool_calls:
                    item["tool_calls"] = [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.name,
                                "arguments": json.dumps(
                                    tc.arguments, ensure_ascii=False
                                )
                                if isinstance(tc.arguments, dict)
                                else str(tc.arguments),
                            },
                        }
                        for tc in msg.tool_calls
                    ]
                formatted_messages.append(item)
            elif msg.role == "tool":
                formatted_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": msg.tool_call_id
                        or f"call_{uuid.uuid4().hex[:8]}",
                        "content": msg.content or "",
                    }
                )

        formatted_tools = None
        if tools:
            formatted_tools = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.parameters,
                    },
                }
                for t in tools
            ]

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": formatted_messages,
        }
        # Nếu mô hình có hỗ trợ cơ chế temperature thì truyền 0.0, ngược lại không dùng
        if self.model not in _unsupported_temperature_models:
            payload["temperature"] = 0.0
        if formatted_tools:
            payload["tools"] = formatted_tools

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        http_client = get_shared_openai_client(self.settings.timeout_seconds)
        try:
            resp = await http_client.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
            # Kiểm tra cơ chế hỗ trợ temperature: nếu mô hình từ chối tham số temperature, tự động loại bỏ và gọi lại
            if resp.status_code == 400 and "temperature" in payload:
                try:
                    err_data = resp.json().get("error", {})
                    param_name = str(err_data.get("param", ""))
                    err_msg = str(err_data.get("message", "")).lower()
                    if param_name == "temperature" or "temperature" in err_msg:
                        logger.info(
                            "Mô hình %s không hỗ trợ tham số temperature. Chuyển sang chế độ không dùng temperature.",
                            self.model,
                        )
                        _unsupported_temperature_models.add(self.model)
                        del payload["temperature"]
                        resp = await http_client.post(
                            f"{self.base_url}/chat/completions",
                            headers=headers,
                            json=payload,
                        )
                except Exception as parse_exc:
                    logger.debug(
                        "Không thể phân tích phản hồi lỗi từ OpenAI: %s", parse_exc
                    )
        except httpx.TimeoutException as exc:
            raise ProviderUnavailableError(
                "openai", f"Hết thời gian chờ (timeout): {exc}"
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderUnavailableError(
                "openai", f"Lỗi mạng khi kết nối OpenAI: {exc}"
            ) from exc

        if resp.status_code == 429:
            raise RateLimitExceededError("openai", resp.text)
        if resp.status_code != 200:
            raise ProviderUnavailableError(
                "openai", f"HTTP {resp.status_code}: {resp.text}"
            )

        data = resp.json()
        choices = data.get("choices", [])
        if not choices:
            raise ProviderUnavailableError(
                "openai", "Không có lựa chọn trả về từ OpenAI API."
            )

        choice = choices[0]
        choice_msg = choice.get("message", {})
        raw_text = choice_msg.get("content")
        thought = choice_msg.get("reasoning_content")

        tool_calls: list[ToolCall] = []
        raw_tool_calls = choice_msg.get("tool_calls") or []
        for tc in raw_tool_calls:
            fn = tc.get("function", {})
            name = fn.get("name", "")
            args_raw = fn.get("arguments", "{}")
            try:
                args = (
                    json.loads(args_raw)
                    if isinstance(args_raw, str)
                    else dict(args_raw)
                )
            except Exception:
                args = {}
            tool_calls.append(
                ToolCall(
                    id=tc.get("id") or f"call_{uuid.uuid4().hex[:8]}",
                    name=name,
                    arguments=args,
                )
            )

        clean_content, final_thought = extract_and_clean_thoughts(raw_text, thought)

        usage = data.get("usage", {})
        in_tokens = usage.get("prompt_tokens", 0)
        out_tokens = usage.get("completion_tokens", 0)

        cost = self.estimate_cost(in_tokens, out_tokens, self.model)
        self.record_spend(cost)

        return LLMResponse(
            content=clean_content,
            thought=final_thought,
            tool_calls=tool_calls,
            usage=TokenUsage(input_tokens=in_tokens, output_tokens=out_tokens),
            estimated_cost_usd=cost,
            model=self.model,
        )


def get_llm_client(settings: LLMSettings | None = None) -> BaseLLMClient:
    """Hàm khởi tạo client phù hợp với cấu hình môi trường."""
    active_settings = settings or llm_settings
    provider = (active_settings.llm_provider or "openai").strip().lower()
    if provider == "google":
        return GoogleGenAIClient(settings=active_settings)
    return OpenAIClient(settings=active_settings)
