"""Action quote, sensitive action request, approval decision, and execution models — PRD §6.2, FR-08, FR-10-15."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from order_care.db.models.base import Base, utc_now

if TYPE_CHECKING:
    from order_care.db.models.orders import Order
    from order_care.db.models.principals import Principal


class ActionQuote(Base):
    __tablename__ = "action_quotes"

    quote_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.order_id"), nullable=False)
    principal_id: Mapped[str] = mapped_column(
        ForeignKey("principals.principal_id"), nullable=False
    )
    action_type: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # cancel, refund
    amount_centavos: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    policy_clause_id: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    quote_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    confirmation_token: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False
    )
    expires_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), default="issued", nullable=False
    )  # issued, confirmed, expired, superseded
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    order: Mapped["Order"] = relationship()
    principal: Mapped["Principal"] = relationship()


class ActionRequest(Base):
    __tablename__ = "action_requests"

    request_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.order_id"), nullable=False, index=True
    )
    principal_id: Mapped[str] = mapped_column(
        ForeignKey("principals.principal_id"), nullable=False
    )
    dataset_release_id: Mapped[str] = mapped_column(
        ForeignKey("dataset_releases.release_id"), nullable=False
    )
    scenario_id: Mapped[str | None] = mapped_column(
        ForeignKey("scenarios.scenario_id"),
        nullable=True,
    )
    action_type: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # cancel, refund
    amount_centavos: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    policy_clause_id: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    quote_id: Mapped[str] = mapped_column(
        ForeignKey("action_quotes.quote_id"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # pending_approval, approved, rejected, expired, withdrawn, needs_reconfirmation
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    approval_expires_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    order: Mapped["Order"] = relationship()
    principal: Mapped["Principal"] = relationship()
    quote: Mapped["ActionQuote"] = relationship()
    decisions: Mapped[list["ApprovalDecision"]] = relationship(back_populates="request")
    executions: Mapped[list["SimulatedExecution"]] = relationship(
        back_populates="request"
    )

    @property
    def execution_status(self) -> str | None:
        return getattr(self, "_execution_status", None)

    @execution_status.setter
    def execution_status(self, value: str | None) -> None:
        self._execution_status = value

    __table_args__ = (
        # Bất biến 2: Một đơn chỉ có một đề nghị nhạy cảm hoạt động tại cùng thời điểm
        Index(
            "uq_active_action_request_per_order",
            "order_id",
            unique=True,
            postgresql_where=(is_active == True),
        ),
    )


class ApprovalDecision(Base):
    __tablename__ = "approval_decisions"

    decision_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    request_id: Mapped[str] = mapped_column(
        ForeignKey("action_requests.request_id"), nullable=False
    )
    request_version: Mapped[int] = mapped_column(Integer, nullable=False)
    approver_id: Mapped[str] = mapped_column(
        ForeignKey("principals.principal_id"), nullable=False
    )
    decision: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # approved, rejected
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    decided_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    request: Mapped["ActionRequest"] = relationship(back_populates="decisions")
    approver: Mapped["Principal"] = relationship()

    __table_args__ = (
        # Bất biến 3: Mỗi phiên bản đề nghị chỉ có một quyết định duyệt có hiệu lực
        UniqueConstraint(
            "request_id", "request_version", name="uq_decision_per_request_version"
        ),
    )


class SimulatedExecution(Base):
    __tablename__ = "simulated_executions"

    execution_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    request_id: Mapped[str] = mapped_column(
        ForeignKey("action_requests.request_id"), nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(
        String(128), unique=True, nullable=False
    )
    lease_owner: Mapped[str | None] = mapped_column(String(64), nullable=True)
    lease_expires_at_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    result_status: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # not_started, in_progress, simulated_succeeded, failed_retryable, failed_final
    amount_centavos: Mapped[int] = mapped_column(Integer, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    executed_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    request: Mapped["ActionRequest"] = relationship(back_populates="executions")
