"""Simulation scenario models — PRD §6.2."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from order_care.db.models.base import Base, utc_now


class Scenario(Base):
    __tablename__ = "scenarios"

    scenario_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    scenario_name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[str] = mapped_column(
        String(32), default="synthetic", nullable=False
    )
    dataset_release_id: Mapped[str] = mapped_column(
        ForeignKey("dataset_releases.release_id"),
        nullable=False,
    )
    generator_version: Mapped[str] = mapped_column(String(32), nullable=False)
    generator_seed: Mapped[int] = mapped_column(Integer, nullable=False)
    base_order_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    business_time: Mapped[str] = mapped_column(String(32), nullable=False)
    modified_fields_json: Mapped[str] = mapped_column(Text, nullable=False)
    expected_flow: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
