"""Cấu hình kết nối cơ sở dữ liệu Order Care."""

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
    database_url: str = Field(
        default="postgresql+psycopg://order_care:order_care_local_dev@127.0.0.1:5432/order_care",
        validation_alias=AliasChoices("database_url", "DATABASE_URL"),
    )
    test_database_url: str = Field(
        default="postgresql+psycopg://order_care:order_care_local_dev@127.0.0.1:5432/order_care_test",
        validation_alias=AliasChoices("test_database_url", "TEST_DATABASE_URL"),
    )
    db_echo: bool = Field(
        default=False,
        validation_alias=AliasChoices("db_echo", "DB_ECHO"),
    )
    db_pool_size: int = Field(
        default=10,
        validation_alias=AliasChoices("db_pool_size", "DB_POOL_SIZE"),
    )
    db_max_overflow: int = Field(
        default=20,
        validation_alias=AliasChoices("db_max_overflow", "DB_MAX_OVERFLOW"),
    )

    @field_validator("database_url", "test_database_url", mode="before")
    @classmethod
    def _normalize_url(cls, v: Any) -> Any:
        if isinstance(v, str):
            return normalize_database_url(v)
        return v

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
        return (
            init_settings,
            env_settings,
            YamlConfigSettingsSource(settings_cls, yaml_file=CONFIG_YAML_PATH),
            dotenv_settings,
            file_secret_settings,
        )


db_settings = DbSettings()
