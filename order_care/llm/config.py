"""Cấu hình mô hình ngôn ngữ cho Order Care — PRD §11 và Technical Design §3."""

from pathlib import Path
from typing import Any

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
CONFIG_YAML_PATH = ROOT_DIR / "config.yaml"


class YamlModelConfigSettingsSource(YamlConfigSettingsSource):
    """Nạp cấu hình từ config.yaml, hỗ trợ cả định dạng phẳng lẫn khối lồng nhau 'llm'."""

    def __init__(self, settings_cls: type[BaseSettings], yaml_file: Path | None = None):
        super().__init__(settings_cls, yaml_file=yaml_file or CONFIG_YAML_PATH)

    def _read_file(self, file_path: Path) -> dict[str, Any]:
        data = super()._read_file(file_path)
        if isinstance(data, dict):
            llm_block = data.get("llm")
            if isinstance(llm_block, dict):
                merged = dict(data)
                for k, v in llm_block.items():
                    target_k = "llm_provider" if k == "provider" else k
                    merged[target_k] = v
                return merged
        return data


class LLMSettings(BaseSettings):
    """Cấu hình kết nối và giới hạn chi phí của mô hình."""

    llm_provider: str = Field(
        default="openai",
        validation_alias=AliasChoices("llm_provider", "LLM_PROVIDER", "provider"),
        description="Nhà cung cấp mô hình: openai (mặc định), google.",
    )
    google_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "google_api_key", "GOOGLE_API_KEY", "GEMINI_API_KEY"
        ),
        description="Khóa API của Google AI Studio (lấy từ .env).",
    )
    google_model: str = Field(
        default="gemma-4-26b-a4b-it",
        validation_alias=AliasChoices("google_model", "GOOGLE_MODEL"),
        description="Mã mô hình Google / Gemma.",
    )
    embedding_model: str = Field(
        default="BAAI/bge-base-en-v1.5",
        description="Mã mô hình vector embeddings.",
    )
    embedding_dimension: int = Field(
        default=768,
        description="Kích thước vector embeddings.",
    )
    embedding_service_url: str | None = Field(
        default=None,
        description="URL của Dedicated Embedding Microservice (lấy từ .env hoặc config.yaml).",
    )
    cloudflare_account_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "cloudflare_account_id",
            "CLOUDFLARE_ACCOUNT_ID",
            "cf_account_id",
            "CF_ACCOUNT_ID",
        ),
        description="ID tài khoản Cloudflare cho Workers AI.",
    )
    cloudflare_api_token: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "cloudflare_api_token",
            "CLOUDFLARE_API_TOKEN",
            "cf_api_token",
            "CF_API_TOKEN",
        ),
        description="API Token Cloudflare cho Workers AI.",
    )
    cloudflare_model: str = Field(
        default="@cf/baai/bge-base-en-v1.5",
        validation_alias=AliasChoices(
            "cloudflare_model",
            "CLOUDFLARE_MODEL",
            "cf_model",
            "CF_MODEL",
        ),
        description="Mã mô hình vector embeddings trên Cloudflare Workers AI.",
    )
    embedding_batch_size: int = Field(
        default=50,
        validation_alias=AliasChoices(
            "embedding_batch_size",
            "EMBEDDING_BATCH_SIZE",
        ),
        description="Kích thước lô tối đa khi tạo vector nhúng qua Cloudflare Workers AI.",
    )
    policy_search_limit: int = Field(
        default=5,
        validation_alias=AliasChoices("policy_search_limit", "POLICY_SEARCH_LIMIT"),
        description="Số điều khoản chính sách tối đa trả về trong tìm kiếm RAG.",
    )
    cors_allow_all: bool = Field(
        default=False,
        validation_alias=AliasChoices("cors_allow_all", "CORS_ALLOW_ALL"),
        description="Cho phép toàn bộ nguồn gốc gọi API (CORS *).",
    )
    cors_origins: str | list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        validation_alias=AliasChoices("cors_origins", "CORS_ORIGINS"),
        description="Danh sách domain cho phép CORS.",
    )
    max_model_calls_per_turn: int = Field(
        default=6,
        validation_alias=AliasChoices(
            "max_model_calls_per_turn", "MAX_MODEL_CALLS_PER_TURN"
        ),
        description="Số lượt gọi mô hình tối đa trong một lượt ReAct.",
    )
    max_tool_calls_per_turn: int = Field(
        default=8,
        validation_alias=AliasChoices(
            "max_tool_calls_per_turn", "MAX_TOOL_CALLS_PER_TURN"
        ),
        description="Số lượt gọi công cụ tối đa trong một lượt ReAct.",
    )
    max_user_message_chars: int = Field(
        default=4000,
        validation_alias=AliasChoices(
            "max_user_message_chars", "MAX_USER_MESSAGE_CHARS"
        ),
        description="Độ dài ký tự tối đa của tin nhắn người dùng.",
    )
    openai_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "openai_api_key",
            "OPENAI_API_KEY",
            "OPENAI_KEY",
            "openai_key",
            "OPENAI_Key",
            "openai_api_key",
        ),
        description="Khóa API OpenAI (lấy từ .env).",
    )
    openai_model: str = Field(
        default="gpt-5-nano",
        validation_alias=AliasChoices("openai_model", "OPENAI_MODEL"),
        description="Mã mô hình OpenAI.",
    )
    openai_base_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("openai_base_url", "OPENAI_BASE_URL"),
        description="URL gốc tùy chỉnh cho OpenAI hoặc dịch vụ tương thích.",
    )

    max_budget_usd: float = Field(
        default=2.50,
        description="Ngân sách mô hình tối đa cho đợt thử nghiệm (USD).",
    )
    current_spend_usd: float = Field(
        default=0.0,
        description="Chi phí ước tính đã chi tiêu trong phiên làm việc (USD).",
    )
    timeout_seconds: float = Field(
        default=30.0,
        description="Thời hạn tối đa cho một lượt gọi mô hình (giây).",
    )
    max_retries: int = Field(
        default=2,
        description="Số lần thử lại tối đa cho lỗi tạm thời.",
    )

    @field_validator("cors_origins")
    @classmethod
    def _parse_cors_origins(cls, v: Any) -> list[str]:
        default_origins = [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
        if isinstance(v, str):
            v_str = v.strip()
            if not v_str:
                return default_origins
            if v_str.startswith("[") and v_str.endswith("]"):
                import json

                try:
                    parsed = json.loads(v_str)
                    if isinstance(parsed, list):
                        return [str(x).strip() for x in parsed if str(x).strip()]
                except Exception:  # noqa: BLE001
                    pass
            return [o.strip() for o in v_str.split(",") if o.strip()]
        if isinstance(v, (list, tuple)):
            clean = [str(o).strip() for o in v if str(o).strip()]
            return clean if clean else default_origins
        return default_origins

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        yaml_file=CONFIG_YAML_PATH,
        yaml_file_encoding="utf-8",
        extra="ignore",
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # ponytail: Priority order: explicit init kwargs > env vars > config.yaml > .env > defaults
        return (
            init_settings,
            env_settings,
            YamlModelConfigSettingsSource(settings_cls, yaml_file=CONFIG_YAML_PATH),
            dotenv_settings,
            file_secret_settings,
        )


llm_settings = LLMSettings()
