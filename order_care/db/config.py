"""Cấu hình kết nối cơ sở dữ liệu Order Care."""

import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]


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

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


db_settings = DbSettings()
