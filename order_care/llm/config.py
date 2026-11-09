"""Cấu hình mô hình ngôn ngữ cho Order Care — PRD §11 và Technical Design §3."""

from pathlib import Path
from typing import Any

from pydantic import Field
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
        import order_care.llm.config as cfg_mod

        super().__init__(settings_cls, yaml_file=yaml_file or cfg_mod.CONFIG_YAML_PATH)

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
        default="google",
        description="Nhà cung cấp mô hình: google (mặc định).",
    )
    google_api_key: str | None = Field(
        default=None,
        description="Khóa API của Google AI Studio (lấy từ .env).",
    )
    google_model: str = Field(
        default="gemma-4-26b-a4b-it",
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
    openai_api_key: str | None = Field(
        default=None,
        description="Khóa API OpenAI (lấy từ .env).",
    )
    openai_model: str = Field(
        default="gpt-6-luna",
        description="Mã mô hình OpenAI.",
    )
    openai_base_url: str | None = Field(
        default=None,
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
        import order_care.llm.config as cfg_mod

        return (
            init_settings,
            env_settings,
            YamlModelConfigSettingsSource(
                settings_cls, yaml_file=cfg_mod.CONFIG_YAML_PATH
            ),
            dotenv_settings,
            file_secret_settings,
        )


llm_settings = LLMSettings()
