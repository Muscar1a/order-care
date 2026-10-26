"""Support case models — PRD §6.2, FR-09, FR-17."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from order_care.db.models.base import Base, utc_now

if TYPE_CHECKING:
    from order_care.db.models.orders import Order
    from order_care.db.models.principals import Principal


class SupportCase(Base):
    __tablename__ = "support_cases"

    case_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.order_id"), nullable=False, index=True
    )
    principal_id: Mapped[str] = mapped_column(
        ForeignKey("principals.principal_id"), nullable=False
    )
    scenario_id: Mapped[str | None] = mapped_column(
        ForeignKey("scenarios.scenario_id"),
        nullable=True,
    )
    issue_type: Mapped[str] = mapped_column(
        String(64), nullable=False
    )  # late_delivery, defective_item, missing_item, etc.
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # open, in_progress, resolved, closed_unresolved
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    order: Mapped["Order"] = relationship()
    principal: Mapped["Principal"] = relationship()

    __table_args__ = (
        # FR-09: Chỉ một ca mở cho cùng đơn và cùng loại vấn đề
        Index(
            "uq_open_case_per_order_issue",
            "order_id",
            "issue_type",
            unique=True,
            postgresql_where=(
                status.in_(
                    ["open", "in_progress", "waiting_customer", "waiting_approval"]
                )
            ),
        ),
    )
