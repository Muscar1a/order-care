"""Kiểm thử kết nối mô hình ngôn ngữ M2-01."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from order_care.llm.client import (
    GoogleGenAIClient,
    OpenAIClient,
    get_llm_client,
)
from order_care.llm.config import LLMSettings
from order_care.llm.types import (
    BudgetExceededError,
    LLMError,
    LLMMessage,
    MissingAPIKeyError,
    ProviderUnavailableError,
    RateLimitExceededError,
    ToolCall,
    ToolDefinition,
)


def test_missing_api_key_raises_error():
    """Kiểm tra khởi tạo client khi thiếu API key sẽ báo lỗi."""
    empty_settings = LLMSettings(
        llm_provider="google",
        google_api_key=None,
        openai_api_key=None,
    )

    with pytest.raises(MissingAPIKeyError) as exc_google:
        GoogleGenAIClient(settings=empty_settings)
    assert "google" in str(exc_google.value)

    empty_settings.llm_provider = "openai"
    with pytest.raises(MissingAPIKeyError) as exc_openai:
        OpenAIClient(settings=empty_settings)
    assert "openai" in str(exc_openai.value)


def test_factory_returns_correct_client():
    """Kiểm tra hàm get_llm_client trả về đúng client theo cấu hình."""
    google_settings = LLMSettings(
        llm_provider="google",
        google_api_key="test_google_key",
    )
    google_client = get_llm_client(settings=google_settings)
    assert isinstance(google_client, GoogleGenAIClient)

    openai_settings = LLMSettings(
        llm_provider="openai",
        openai_api_key="test_openai_key",
    )
    openai_client = get_llm_client(settings=openai_settings)
    assert isinstance(openai_client, OpenAIClient)


def test_factory_unsupported_provider():
    """Kiểm tra báo lỗi khi cung cấp tên provider không hợp lệ."""
    invalid_settings = MagicMock(spec=LLMSettings)
    invalid_settings.llm_provider = "unknown"
    with pytest.raises(LLMError) as exc:
        get_llm_client(settings=invalid_settings)
    assert "không được hỗ trợ" in str(exc.value)


def test_cost_estimation_rules():
    """Kiểm tra quy tắc ước tính chi phí theo tài liệu thiết kế kỹ thuật."""
    settings = LLMSettings(google_api_key="fake")
    client = GoogleGenAIClient(settings=settings)

    # Gemma miễn phí trên AI Studio
    gemma_cost = client.estimate_cost(1000, 200, "gemma-4-26b-a4b-it")
    assert gemma_cost == 0.0

    # gpt-6-luna: 0.10$/1M input, 0.50$/1M output
    openai_cost = client.estimate_cost(10_000, 2_000, "gpt-6-luna")
    assert openai_cost == 0.002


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

    mock_part_text = MagicMock()
    mock_part_text.text = "Xin chào, tôi là trợ lý đơn hàng."
    mock_part_text.function_call = None

    mock_part_fc = MagicMock()
    mock_part_fc.text = None
    mock_part_fc.function_call.name = "get_order"
    mock_part_fc.function_call.args = {"order_id": "ord_100"}

    mock_candidate = MagicMock()
    mock_candidate.content.parts = [mock_part_text, mock_part_fc]

    mock_raw_res = MagicMock()
    mock_raw_res.candidates = [mock_candidate]
    mock_raw_res.usage_metadata.prompt_token_count = 150
    mock_raw_res.usage_metadata.candidates_token_count = 45

    client.client.aio.models.generate_content = AsyncMock(return_value=mock_raw_res)

    messages = [
        LLMMessage(role="system", content="Bạn là trợ lý."),
        LLMMessage(role="user", content="Tra cứu đơn ord_100"),
    ]
    tools = [
        ToolDefinition(
            name="get_order",
            description="Tra cứu đơn hàng",
            parameters={
                "type": "OBJECT",
                "properties": {"order_id": {"type": "STRING"}},
                "required": ["order_id"],
            },
        )
    ]

    res = await client.complete(messages=messages, tools=tools)

    assert res.content == "Xin chào, tôi là trợ lý đơn hàng."
    assert len(res.tool_calls) == 1
    assert res.tool_calls[0].name == "get_order"
    assert res.tool_calls[0].arguments == {"order_id": "ord_100"}
    assert res.usage.input_tokens == 150
    assert res.usage.output_tokens == 45
    assert res.estimated_cost_usd == 0.0


@pytest.mark.anyio
async def test_google_client_error_handling():
    """Kiểm tra xử lý lỗi rate limit và provider unavailable của Google."""
    settings = LLMSettings(google_api_key="fake_key")
    client = GoogleGenAIClient(settings=settings)

    client.client.aio.models.generate_content = AsyncMock(
        side_effect=Exception("Resource has been exhausted (e.g. check quota, 429)")
    )
    with pytest.raises(RateLimitExceededError):
        await client.complete([LLMMessage(role="user", content="Test")])

    client.client.aio.models.generate_content = AsyncMock(
        side_effect=Exception("Failed to establish a new connection")
    )
    with pytest.raises(ProviderUnavailableError):
        await client.complete([LLMMessage(role="user", content="Test")])


@pytest.mark.anyio
async def test_openai_client_complete_mock():
    """Kiểm tra OpenAIClient xử lý hoàn thành hội thoại và lệnh gọi công cụ."""
    settings = LLMSettings(
        openai_api_key="fake_key",
        openai_model="gpt-6-luna",
    )
    client = OpenAIClient(settings=settings)

    mock_tool_call = MagicMock()
    mock_tool_call.id = "call_abc"
    mock_tool_call.function.name = "get_order"
    mock_tool_call.function.arguments = '{"order_id": "ord_200"}'

    mock_choice = MagicMock()
    mock_choice.message.content = "Đang tra cứu..."
    mock_choice.message.tool_calls = [mock_tool_call]

    mock_res = MagicMock()
    mock_res.choices = [mock_choice]
    mock_res.usage.prompt_tokens = 500
    mock_res.usage.completion_tokens = 100

    client.client.chat.completions.create = AsyncMock(return_value=mock_res)

    res = await client.complete(
        messages=[LLMMessage(role="user", content="Đơn ord_200")],
        tools=[
            ToolDefinition(
                name="get_order",
                description="Tra cứu",
                parameters={"type": "object", "properties": {}},
            )
        ],
    )

    assert res.content == "Đang tra cứu..."
    assert len(res.tool_calls) == 1
    assert res.tool_calls[0].id == "call_abc"
    assert res.tool_calls[0].name == "get_order"
    assert res.tool_calls[0].arguments == {"order_id": "ord_200"}
    assert res.usage.total_tokens == 600
    assert res.estimated_cost_usd > 0.0


@pytest.mark.anyio
async def test_openai_client_error_handling():
    """Kiểm tra xử lý lỗi rate limit và provider unavailable của OpenAI."""
    settings = LLMSettings(openai_api_key="fake_key")
    client = OpenAIClient(settings=settings)

    client.client.chat.completions.create = AsyncMock(
        side_effect=Exception("Rate limit exceeded 429")
    )
    with pytest.raises(RateLimitExceededError):
        await client.complete([LLMMessage(role="user", content="Test")])

    client.client.chat.completions.create = AsyncMock(
        side_effect=Exception("Connection refused")
    )
    with pytest.raises(ProviderUnavailableError):
        await client.complete([LLMMessage(role="user", content="Test")])


def test_extract_and_clean_thoughts():
    """Kiểm tra bóc tách thinking process khỏi nội dung phản hồi cuối."""
    from order_care.llm.client import extract_and_clean_thoughts

    # 1. Trường hợp có thẻ <think>
    raw_1 = "<think>Tra cứu đơn dev_01\nCần lịch sự</think>Chào bạn, đơn của bạn đã giao."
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

    res = await client.complete([LLMMessage(role="user", content="Đơn hàng của tôi đâu?")])

    # Đảm bảo content chỉ chứa câu trả lời cuối, KHÔNG chứa suy nghĩ nội bộ
    assert res.content == "Chào bạn! Đơn hàng của bạn đang được vận chuyển."
    assert res.thought == "Suy nghĩ nội bộ: Tìm đơn hàng dev_ord_027..."


def test_yaml_config_loading(tmp_path):
    """Kiểm tra LLMSettings nạp cấu hình từ tệp YAML."""
    yaml_file = tmp_path / "config.yaml"
    yaml_file.write_text(
        "llm_provider: openai\n"
        "google_model: custom-gemini-pro\n"
        "openai_model: gpt-4o\n"
        "openai_base_url: https://api.deepseek.com/v1\n"
        "timeout_seconds: 45.0\n"
        "max_retries: 3\n",
        encoding="utf-8",
    )

    with patch("order_care.llm.config.CONFIG_YAML_PATH", yaml_file):
        settings = LLMSettings()

    assert settings.llm_provider == "openai"
    assert settings.google_model == "custom-gemini-pro"
    assert settings.openai_model == "gpt-4o"
    assert settings.openai_base_url == "https://api.deepseek.com/v1"
    assert settings.timeout_seconds == 45.0
    assert settings.max_retries == 3


def test_yaml_config_nested_block(tmp_path):
    """Kiểm tra LLMSettings hỗ trợ cả khối lồng nhau 'llm' trong tệp YAML."""
    yaml_file = tmp_path / "config.yaml"
    yaml_file.write_text(
        "llm:\n"
        "  provider: openai\n"
        "  google_model: gemini-2.5-flash\n"
        "  openai_model: gpt-4o-mini\n",
        encoding="utf-8",
    )

    with patch("order_care.llm.config.CONFIG_YAML_PATH", yaml_file):
        settings = LLMSettings()

    assert settings.llm_provider == "openai"
    assert settings.google_model == "gemini-2.5-flash"
    assert settings.openai_model == "gpt-4o-mini"


def test_openai_client_custom_base_url():
    """Kiểm tra OpenAIClient truyền đúng base_url tùy chỉnh khi khởi tạo."""
    settings = LLMSettings(
        openai_api_key="test_key",
        openai_base_url="https://api.deepseek.com/v1",
    )
    with patch("openai.AsyncOpenAI") as mock_openai:
        OpenAIClient(settings=settings)
        mock_openai.assert_called_once_with(
            api_key="test_key",
            base_url="https://api.deepseek.com/v1",
        )
