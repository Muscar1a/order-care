"""Cấu hình kết nối cơ sở dữ liệu Order Care."""

import os
from pathlib import Path
from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]


def normalize_database_url(url: str) -> str:
    """Chuẩn hóa URL kết nối PostgreSQL cho SQLAlchemy psycopg3 (hỗ trợ Supabase/Neon/Render)."""
    if not url:
        return url
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://") and not url.startswith("postgresql+psycopg://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


class DbSettings(BaseSettings):
    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://order_care:order_care_local_dev@127.0.0.1:5432/order_care",
    )
    test_database_url: str = os.getenv(
        "TEST_DATABASE_URL",
        "postgresql+psycopg://order_care:order_care_local_dev@127.0.0.1:5432/order_care_test",
    )
    db_echo: bool = False
    db_pool_size: int = 10
    db_max_overflow: int = 20

    @field_validator("database_url", "test_database_url", mode="before")
    @classmethod
    def _normalize_url(cls, v: Any) -> Any:
        if isinstance(v, str):
            return normalize_database_url(v)
        return v


    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


db_settings = DbSettings()
