"""Cấu hình mô hình ngôn ngữ cho Order Care — PRD §11 và Technical Design §3."""

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]


class LLMSettings(BaseSettings):
    """Cấu hình kết nối và giới hạn chi phí của mô hình."""

    llm_provider: Literal["google", "openai"] = Field(
        default="google",
        description="Nhà cung cấp mô hình: google (mặc định), openai.",
    )
    google_api_key: str | None = Field(
        default=None,
        description="Khóa API của Google AI Studio.",
    )
    google_model: str = Field(
        default="gemma-4-26b-a4b-it",
        description="Mã mô hình Gemma trên Google AI Studio.",
    )
    openai_api_key: str | None = Field(
        default=None,
        description="Khóa API OpenAI (tùy chọn dự phòng).",
    )
    openai_model: str = Field(
        default="gpt-6-luna",
        description="Mã mô hình OpenAI.",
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
        default=1,
        description="Số lần thử lại tối đa cho lỗi tạm thời.",
    )

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


llm_settings = LLMSettings()
