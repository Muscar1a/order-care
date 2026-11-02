"""Client gọi mô hình ngôn ngữ với bộ theo dõi ngân sách và xử lý lỗi."""

import json
import re
import uuid
from abc import ABC, abstractmethod
from typing import Any

from order_care.llm.config import LLMSettings, llm_settings
from order_care.llm.types import (
    BudgetExceededError,
    LLMError,
    LLMMessage,
    LLMResponse,
    MissingAPIKeyError,
    ProviderUnavailableError,
    RateLimitExceededError,
    TokenUsage,
    ToolCall,
    ToolDefinition,
)


def extract_and_clean_thoughts(
    text: str | None,
    thought: str | None = None,
) -> tuple[str | None, str | None]:
    """Tách riêng quá trình suy luận (thought/reasoning) khỏi nội dung câu trả lời cuối."""
    cleaned_text = text
    accumulated_thought = thought

    if cleaned_text:
        # Bóc tách các thẻ suy luận dạng <think>...</think> hoặc <thought>...</thought>
        matches = re.findall(
            r"<(?:think|thought)>(.*?)</(?:think|thought)>",
            cleaned_text,
            flags=re.DOTALL | re.IGNORECASE,
        )
        if matches:
            tag_thoughts = "\n\n".join(m.strip() for m in matches if m.strip())
            accumulated_thought = (
                f"{accumulated_thought}\n\n{tag_thoughts}".strip()
                if accumulated_thought
                else tag_thoughts
            )
            cleaned_text = re.sub(
                r"<(?:think|thought)>.*?</(?:think|thought)>",
                "",
                cleaned_text,
                flags=re.DOTALL | re.IGNORECASE,
            ).strip()

    cleaned_text = cleaned_text.strip() if cleaned_text else None
    accumulated_thought = (
        accumulated_thought.strip() if accumulated_thought else None
    )
    return cleaned_text, accumulated_thought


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
        if "gpt-6-luna" in model.lower():
            in_cost = (input_tokens / 1_000_000) * 0.10
            out_cost = (output_tokens / 1_000_000) * 0.50
            return round(in_cost + out_cost, 6)
        return 0.0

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


class OpenAIClient(BaseLLMClient):
    """Client kết nối OpenAI Responses API cho phương án dự phòng."""

    def __init__(self, settings: LLMSettings | None = None):
        super().__init__(settings)
        if not self.settings.openai_api_key:
            raise MissingAPIKeyError("openai")

        from openai import AsyncOpenAI

        self.client = AsyncOpenAI(api_key=self.settings.openai_api_key)

    async def complete(
        self,
        messages: list[LLMMessage],
        tools: list[ToolDefinition] | None = None,
    ) -> LLMResponse:
        self.check_budget()
        formatted_messages = []
        for m in messages:
            entry: dict[str, Any] = {"role": m.role}
            if m.content is not None:
                entry["content"] = m.content
            if m.tool_calls:
                entry["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": json.dumps(tc.arguments, ensure_ascii=False),
                        },
                    }
                    for tc in m.tool_calls
                ]
            if m.tool_call_id:
                entry["tool_call_id"] = m.tool_call_id
            if m.name:
                entry["name"] = m.name
            formatted_messages.append(entry)

        kwargs: dict[str, Any] = {
            "model": self.settings.openai_model,
            "messages": formatted_messages,
        }
        if tools:
            kwargs["tools"] = [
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

        try:
            res = await self.client.chat.completions.create(**kwargs)
        except Exception as exc:
            err_str = str(exc).lower()
            if "rate limit" in err_str or "quota" in err_str or "429" in err_str:
                raise RateLimitExceededError("openai", str(exc)) from exc
            raise ProviderUnavailableError("openai", str(exc)) from exc

        choice = res.choices[0]
        tool_calls: list[ToolCall] = []
        if choice.message.tool_calls:
            for tc in choice.message.tool_calls:
                args = {}
                if tc.function.arguments:
                    try:
                        args = json.loads(tc.function.arguments)
                    except json.JSONDecodeError:
                        args = {"raw": tc.function.arguments}
                tool_calls.append(
                    ToolCall(
                        id=tc.id,
                        name=tc.function.name,
                        arguments=args,
                    )
                )

        in_tokens = res.usage.prompt_tokens if res.usage else 0
        out_tokens = res.usage.completion_tokens if res.usage else 0
        cost = self.estimate_cost(in_tokens, out_tokens, self.settings.openai_model)
        self.record_spend(cost)

        raw_content = choice.message.content
        reasoning = getattr(choice.message, "reasoning_content", None)
        clean_content, final_thought = extract_and_clean_thoughts(raw_content, reasoning)

        return LLMResponse(
            content=clean_content,
            thought=final_thought,
            tool_calls=tool_calls,
            usage=TokenUsage(input_tokens=in_tokens, output_tokens=out_tokens),
            estimated_cost_usd=cost,
            model=self.settings.openai_model,
        )


def get_llm_client(settings: LLMSettings | None = None) -> BaseLLMClient:
    """Hàm khởi tạo client phù hợp với cấu hình môi trường."""
    active_settings = settings or llm_settings
    provider = active_settings.llm_provider

    if provider == "google":
        return GoogleGenAIClient(settings=active_settings)
    if provider == "openai":
        return OpenAIClient(settings=active_settings)

    raise LLMError(f"Nhà cung cấp mô hình không được hỗ trợ: {provider}")
