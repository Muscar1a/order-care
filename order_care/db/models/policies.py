"""Policy release and vector clause models — PRD §6.2, FR-06, pgvector."""

from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from order_care.db.models.base import Base, utc_now


class PolicyRelease(Base):
    __tablename__ = "policy_releases"

    release_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    effective_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    effective_to: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    clauses: Mapped[list["PolicyClause"]] = relationship(back_populates="release")


class PolicyClause(Base):
    __tablename__ = "policy_clauses"

    clause_pk: Mapped[str] = mapped_column(
        String(128), primary_key=True
    )  # {version}_{clause_id}_{language}
    release_id: Mapped[str] = mapped_column(
        ForeignKey("policy_releases.release_id"), nullable=False
    )
    clause_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    topic: Mapped[str] = mapped_column(String(64), nullable=False)
    language: Mapped[str] = mapped_column(String(8), nullable=False)  # vi, en
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    text_content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(768), nullable=True
    )

    release: Mapped["PolicyRelease"] = relationship(back_populates="clauses")

    __table_args__ = (
        UniqueConstraint(
            "release_id", "clause_id", "language", name="uq_clause_version_lang"
        ),
    )
