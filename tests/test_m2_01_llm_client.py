"""Kiểm thử kết nối mô hình ngôn ngữ M2-01."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from order_care.llm.client import (
    GoogleGenAIClient,
    get_llm_client,
)
from order_care.llm.config import LLMSettings
from order_care.llm.types import (
    BudgetExceededError,
    LLMMessage,
    MissingAPIKeyError,
    ProviderUnavailableError,
    RateLimitExceededError,
    ToolDefinition,
)


def test_missing_api_key_raises_error():
    """Kiểm tra khởi tạo client khi thiếu API key sẽ báo lỗi."""
    empty_settings = LLMSettings(
        llm_provider="google",
        google_api_key=None,
    )

    with pytest.raises(MissingAPIKeyError) as exc_google:
        GoogleGenAIClient(settings=empty_settings)
    assert "google" in str(exc_google.value)


def test_factory_returns_correct_client():
    """Kiểm tra hàm get_llm_client trả về đúng client theo cấu hình."""
    google_settings = LLMSettings(
        llm_provider="google",
        google_api_key="test_google_key",
    )
    google_client = get_llm_client(settings=google_settings)
    assert isinstance(google_client, GoogleGenAIClient)


def test_cost_estimation_rules():
    """Kiểm tra quy tắc ước tính chi phí theo tài liệu thiết kế kỹ thuật."""
    settings = LLMSettings(google_api_key="fake")
    client = GoogleGenAIClient(settings=settings)

    # Gemma miễn phí trên AI Studio
    gemma_cost = client.estimate_cost(1000, 200, "gemma-4-26b-a4b-it")
    assert gemma_cost == 0.0

    # gpt-6-luna: 0.10$/1M input, 0.50$/1M output
    cost = client.estimate_cost(10_000, 2_000, "gpt-6-luna")
    assert cost == 0.002


def test_budget_exceeded_check():
    """Kiểm tra chặn gọi mô hình khi chạm hoặc vượt ngưỡng ngân sách."""
    settings = LLMSettings(
        google_api_key="fake",
        max_budget_usd=2.50,
        current_spend_usd=2.5001,
    )
    client = GoogleGenAIClient(settings=settings)

    with pytest.raises(BudgetExceededError):
        client.check_budget()


@pytest.mark.anyio
async def test_google_client_complete_mock():
    """Kiểm tra GoogleGenAIClient xử lý văn bản, lời gọi công cụ và token metadata."""
    settings = LLMSettings(
        google_api_key="fake_key",
        google_model="gemma-4-26b-a4b-it",
    )
    client = GoogleGenAIClient(settings=settings)

    mock_func_call = MagicMock()
    mock_func_call.name = "get_order"
    mock_func_call.args = {"order_id": "ord_100"}

    mock_part_call = MagicMock()
    mock_part_call.thought = None
    mock_part_call.function_call = mock_func_call
    mock_part_call.text = None

    mock_candidate = MagicMock()
    mock_candidate.content.parts = [mock_part_call]

    mock_res = MagicMock()
    mock_res.candidates = [mock_candidate]
    mock_res.usage_metadata.prompt_token_count = 120
    mock_res.usage_metadata.candidates_token_count = 30

    client.client.aio.models.generate_content = AsyncMock(return_value=mock_res)

    res = await client.complete(
        messages=[LLMMessage(role="user", content="Tra cứu đơn ord_100")],
        tools=[
            ToolDefinition(
                name="get_order",
                description="Tra cứu",
                parameters={"type": "object", "properties": {}},
            )
        ],
    )

    assert len(res.tool_calls) == 1
    assert res.tool_calls[0].name == "get_order"
    assert res.tool_calls[0].arguments == {"order_id": "ord_100"}
    assert res.usage.input_tokens == 120
    assert res.usage.output_tokens == 30
    assert res.model == "gemma-4-26b-a4b-it"


@pytest.mark.anyio
async def test_google_client_error_handling():
    """Kiểm tra xử lý lỗi rate limit và provider unavailable."""
    settings = LLMSettings(google_api_key="fake_key")
    client = GoogleGenAIClient(settings=settings)

    client.client.aio.models.generate_content = AsyncMock(
        side_effect=Exception("Resource has been exhausted (e.g. check quota)")
    )
    with pytest.raises(RateLimitExceededError):
        await client.complete([LLMMessage(role="user", content="Test")])

    client.client.aio.models.generate_content = AsyncMock(
        side_effect=Exception("Failed to establish a new connection")
    )
    with pytest.raises(ProviderUnavailableError):
        await client.complete([LLMMessage(role="user", content="Test")])


def test_extract_and_clean_thoughts():
    """Kiểm tra bóc tách thinking process khỏi nội dung phản hồi cuối."""
    from order_care.llm.client import extract_and_clean_thoughts

    # 1. Trường hợp có thẻ <think>
    raw_1 = (
        "<think>Tra cứu đơn dev_01\nCần lịch sự</think>Chào bạn, đơn của bạn đã giao."
    )
    content_1, thought_1 = extract_and_clean_thoughts(raw_1)
    assert content_1 == "Chào bạn, đơn của bạn đã giao."
    assert thought_1 == "Tra cứu đơn dev_01\nCần lịch sự"

    # 2. Trường hợp có thẻ <thought>
    raw_2 = "<thought>Kiểm tra quyền truy cập</thought>Đơn hàng hợp lệ."
    content_2, thought_2 = extract_and_clean_thoughts(raw_2)
    assert content_2 == "Đơn hàng hợp lệ."
    assert thought_2 == "Kiểm tra quyền truy cập"

    # 3. Trường hợp thought được truyền từ part.thought của SDK
    raw_3 = "Câu trả lời cuối cùng."
    sdk_thought = "Suy nghĩ nội bộ từ SDK"
    content_3, thought_3 = extract_and_clean_thoughts(raw_3, thought=sdk_thought)
    assert content_3 == "Câu trả lời cuối cùng."
    assert thought_3 == "Suy nghĩ nội bộ từ SDK"

    # 4. Trường hợp không có thought
    raw_4 = "Nội dung thông thường không có suy nghĩ."
    content_4, thought_4 = extract_and_clean_thoughts(raw_4)
    assert content_4 == "Nội dung thông thường không có suy nghĩ."
    assert thought_4 is None


@pytest.mark.anyio
async def test_google_client_separates_thinking_part():
    """Kiểm tra GoogleGenAIClient tách riêng part.thought khỏi content."""
    settings = LLMSettings(google_api_key="fake_key", google_model="gemma-4-26b-a4b-it")
    with patch("google.genai.Client"):
        client = GoogleGenAIClient(settings=settings)

    mock_part_thought = MagicMock()
    mock_part_thought.thought = True
    mock_part_thought.text = "Suy nghĩ nội bộ: Tìm đơn hàng dev_ord_027..."
    mock_part_thought.function_call = None

    mock_part_answer = MagicMock()
    mock_part_answer.thought = None
    mock_part_answer.text = "Chào bạn! Đơn hàng của bạn đang được vận chuyển."
    mock_part_answer.function_call = None

    mock_candidate = MagicMock()
    mock_candidate.content.parts = [mock_part_thought, mock_part_answer]

    mock_res = MagicMock()
    mock_res.candidates = [mock_candidate]
    mock_res.usage_metadata.prompt_token_count = 100
    mock_res.usage_metadata.candidates_token_count = 50

    client.client.aio.models.generate_content = AsyncMock(return_value=mock_res)

    res = await client.complete(
        [LLMMessage(role="user", content="Đơn hàng của tôi đâu?")]
    )

    # Đảm bảo content chỉ chứa câu trả lời cuối, KHÔNG chứa suy nghĩ nội bộ
    assert res.content == "Chào bạn! Đơn hàng của bạn đang được vận chuyển."
    assert res.thought == "Suy nghĩ nội bộ: Tìm đơn hàng dev_ord_027..."


def test_yaml_config_loading(tmp_path):
    """Kiểm tra LLMSettings nạp cấu hình từ tệp YAML."""
    yaml_file = tmp_path / "config.yaml"
    yaml_file.write_text(
        "llm_provider: google\n"
        "google_model: custom-gemini-pro\n"
        "timeout_seconds: 45.0\n"
        "max_retries: 3\n",
        encoding="utf-8",
    )

    with patch("order_care.llm.config.CONFIG_YAML_PATH", yaml_file):
        settings = LLMSettings()

    assert settings.llm_provider == "google"
    assert settings.google_model == "custom-gemini-pro"
    assert settings.timeout_seconds == 45.0
    assert settings.max_retries == 3


def test_yaml_config_nested_block(tmp_path):
    """Kiểm tra LLMSettings hỗ trợ cả khối lồng nhau 'llm' trong tệp YAML."""
    yaml_file = tmp_path / "config.yaml"
    yaml_file.write_text(
        "llm:\n  provider: google\n  google_model: gemini-2.5-flash\n",
        encoding="utf-8",
    )

    with patch("order_care.llm.config.CONFIG_YAML_PATH", yaml_file):
        settings = LLMSettings()

    assert settings.llm_provider == "google"
    assert settings.google_model == "gemini-2.5-flash"


def test_openai_client_missing_key():
    """Kiểm tra khởi tạo OpenAIClient khi thiếu API key sẽ báo lỗi."""
    empty_settings = LLMSettings(
        llm_provider="openai",
        openai_api_key=None,
    )
    with patch.dict("os.environ", {}, clear=True):
        with pytest.raises(MissingAPIKeyError) as exc_openai:
            from order_care.llm.client import OpenAIClient

            OpenAIClient(settings=empty_settings)
    assert "openai" in str(exc_openai.value)


@pytest.mark.anyio
async def test_openai_client_complete_with_mock_httpx(monkeypatch):
    """Kiểm tra OpenAIClient hoàn thành hội thoại và xử lý tool calls qua HTTP."""
    import httpx

    from order_care.llm.client import OpenAIClient

    settings = LLMSettings(
        llm_provider="openai",
        openai_api_key="sk-mock-key",
        openai_model="gpt-5-nano",
    )
    client = OpenAIClient(settings=settings)

    mock_resp_data = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "Xin chào! Tôi có thể giúp gì?",
                    "reasoning_content": "Suy luận logic...",
                    "tool_calls": [
                        {
                            "id": "call_12345",
                            "type": "function",
                            "function": {
                                "name": "get_order",
                                "arguments": '{"order_id": "ord_123"}',
                            },
                        }
                    ],
                }
            }
        ],
        "usage": {
            "prompt_tokens": 50,
            "completion_tokens": 20,
        },
    }

    class MockResponse:
        status_code = 200
        text = "ok"

        def json(self):
            return mock_resp_data

    async def mock_post(*args, **kwargs):
        return MockResponse()

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    messages = [LLMMessage(role="user", content="Kiểm tra đơn hàng")]
    tools = [
        ToolDefinition(
            name="get_order",
            description="Lấy thông tin đơn hàng",
            parameters={
                "type": "object",
                "properties": {"order_id": {"type": "string"}},
            },
        )
    ]

    res = await client.complete(messages, tools=tools)
    assert res.content == "Xin chào! Tôi có thể giúp gì?"
    assert res.thought == "Suy luận logic..."
    assert len(res.tool_calls) == 1
    assert res.tool_calls[0].name == "get_order"
    assert res.tool_calls[0].arguments == {"order_id": "ord_123"}
    assert res.usage.input_tokens == 50
    assert res.usage.output_tokens == 20
    assert res.model == "gpt-5-nano"


@pytest.mark.anyio
async def test_openai_client_adaptive_temperature_detection(monkeypatch):
    """Kiểm tra cơ chế tự thích ứng: bỏ temperature khi mô hình không hỗ trợ."""
    import httpx

    from order_care.llm.client import OpenAIClient, _unsupported_temperature_models

    test_model = "custom-test-reasoning-model"
    _unsupported_temperature_models.discard(test_model)

    settings = LLMSettings(
        llm_provider="openai",
        openai_api_key="sk-mock-key",
        openai_model=test_model,
    )
    client = OpenAIClient(settings=settings)

    captured_payloads = []

    class MockResponse:
        def __init__(self, status_code, data):
            self.status_code = status_code
            self.text = "mock error" if status_code != 200 else "ok"
            self._data = data

        def json(self):
            return self._data

    async def mock_post(*args, **kwargs):
        payload = kwargs.get("json", {})
        captured_payloads.append(dict(payload))

        # Lần 1: Nếu có temperature -> Trả về lỗi 400 Unsupported value
        if "temperature" in payload:
            return MockResponse(
                400,
                {
                    "error": {
                        "message": "Unsupported value: 'temperature' does not support 0.0 with this model.",
                        "type": "invalid_request_error",
                        "param": "temperature",
                        "code": "unsupported_value",
                    }
                },
            )
        # Lần 2 (hoặc không có temperature) -> Thành công 200
        return MockResponse(
            200,
            {
                "choices": [
                    {"message": {"role": "assistant", "content": "Thành công"}}
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    # Lượt 1: Thử có temperature = 0.0 -> nhận lỗi 400 -> tự retry không có temperature -> thành công
    res1 = await client.complete([LLMMessage(role="user", content="Test lượt 1")])
    assert res1.content == "Thành công"
    assert len(captured_payloads) == 2
    assert captured_payloads[0].get("temperature") == 0.0
    assert "temperature" not in captured_payloads[1]
    assert test_model in _unsupported_temperature_models

    # Lượt 2: Mô hình đã được ghi nhận không hỗ trợ -> gửi thẳng không có temperature
    captured_payloads.clear()
    res2 = await client.complete([LLMMessage(role="user", content="Test lượt 2")])
    assert res2.content == "Thành công"
    assert len(captured_payloads) == 1
    assert "temperature" not in captured_payloads[0]
