"""Mô hình dữ liệu SQLAlchemy 2 cho Order Care — M1-01."""

from datetime import datetime, timezone

from pgvector.sqlalchemy import Vector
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
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


# 1. Quản lý bản phát hành dữ liệu (PRD §6.2)
class DatasetRelease(Base):
    __tablename__ = "dataset_releases"

    release_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dataset_name: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    license: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    report_json: Mapped[str] = mapped_column(Text, nullable=False)


# 2. Người dùng và phiên đăng nhập (PRD §3, §6.2, NFR-05)
class Principal(Base):
    __tablename__ = "principals"

    principal_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # customer, support_agent, approver, operator
    full_name: Mapped[str] = mapped_column(String(128), nullable=False)
    customer_id_mapping: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    sessions: Mapped[list["UserSession"]] = relationship(
        back_populates="principal", cascade="all, delete-orphan"
    )


class UserSession(Base):
    __tablename__ = "user_sessions"

    session_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_token_hash: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False
    )
    principal_id: Mapped[str] = mapped_column(
        ForeignKey("principals.principal_id", ondelete="CASCADE"), nullable=False
    )
    csrf_token: Mapped[str] = mapped_column(String(64), nullable=False)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    expires_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    last_active_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    principal: Mapped["Principal"] = relationship(back_populates="sessions")


# 3. Đơn hàng, dòng hàng và thanh toán (PRD §6.2, §6.3)
class Order(Base):
    __tablename__ = "orders"

    order_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    order_status: Mapped[str] = mapped_column(String(32), nullable=False)
    order_purchase_timestamp: Mapped[str] = mapped_column(String(32), nullable=False)
    order_approved_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    order_delivered_carrier_date: Mapped[str | None] = mapped_column(
        String(32), nullable=True
    )
    order_delivered_customer_date: Mapped[str | None] = mapped_column(
        String(32), nullable=True
    )
    order_estimated_delivery_date: Mapped[str] = mapped_column(
        String(32), nullable=False
    )
    is_scenario_override: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    payments: Mapped[list["PaymentComponent"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.order_id", ondelete="CASCADE"), primary_key=True
    )
    order_item_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[str] = mapped_column(String(64), nullable=False)
    seller_id: Mapped[str] = mapped_column(String(64), nullable=False)
    price_centavos: Mapped[int] = mapped_column(Integer, nullable=False)
    freight_value_centavos: Mapped[int] = mapped_column(Integer, nullable=False)

    order: Mapped["Order"] = relationship(back_populates="items")


class PaymentComponent(Base):
    __tablename__ = "payment_components"

    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.order_id", ondelete="CASCADE"), primary_key=True
    )
    payment_sequential: Mapped[int] = mapped_column(Integer, primary_key=True)
    payment_type: Mapped[str] = mapped_column(String(32), nullable=False)
    payment_installments: Mapped[int] = mapped_column(Integer, nullable=False)
    payment_value_centavos: Mapped[int] = mapped_column(Integer, nullable=False)

    order: Mapped["Order"] = relationship(back_populates="payments")


# 4. Tình huống giả lập (PRD §6.2)
class Scenario(Base):
    __tablename__ = "scenarios"

    scenario_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    scenario_name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[str] = mapped_column(
        String(32), default="synthetic", nullable=False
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


# 5. Hội thoại và tin nhắn (PRD §6.2)
class Conversation(Base):
    __tablename__ = "conversations"

    conversation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    principal_id: Mapped[str] = mapped_column(
        ForeignKey("principals.principal_id"), nullable=False, index=True
    )
    selected_order_id: Mapped[str | None] = mapped_column(
        ForeignKey("orders.order_id"), nullable=True
    )
    scenario_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )


class Message(Base):
    __tablename__ = "messages"

    message_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("conversations.conversation_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sender_role: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # customer, assistant, system
    sender_id: Mapped[str] = mapped_column(String(64), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    message_order: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")


# 6. Hồ sơ hỗ trợ (PRD §6.2, FR-09, FR-17)
class SupportCase(Base):
    __tablename__ = "support_cases"

    case_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.order_id"), nullable=False, index=True
    )
    principal_id: Mapped[str] = mapped_column(
        ForeignKey("principals.principal_id"), nullable=False
    )
    scenario_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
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


# 7. Bản chào hành động (PRD §6.2, FR-08: Action Quote - 15 phút)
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


# 8. Yêu cầu hành động nhạy cảm (PRD §6.2, FR-10, FR-11, Bất biến 2)
class ActionRequest(Base):
    __tablename__ = "action_requests"

    request_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.order_id"), nullable=False, index=True
    )
    principal_id: Mapped[str] = mapped_column(
        ForeignKey("principals.principal_id"), nullable=False
    )
    scenario_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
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

    __table_args__ = (
        # Bất biến 2: Một đơn chỉ có một đề nghị nhạy cảm hoạt động tại cùng thời điểm
        Index(
            "uq_active_action_request_per_order",
            "order_id",
            unique=True,
            postgresql_where=(is_active == True),
        ),
    )


# 9. Quyết định duyệt (PRD §6.2, FR-12, FR-13, Bất biến 3)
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


# 10. Thực thi mô phỏng (PRD §6.2, FR-14, FR-15, Bất biến 7, 10)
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


# 11. Chính sách và Véc-tơ truy xuất (PRD §6.2, FR-06, pgvector)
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
    embedding = mapped_column(Vector(768), nullable=True)

    release: Mapped["PolicyRelease"] = relationship(back_populates="clauses")

    __table_args__ = (
        UniqueConstraint(
            "release_id", "clause_id", "language", name="uq_clause_version_lang"
        ),
    )


# 12. Nhật ký kiểm toán và vận hành (PRD §6.2, FR-19, FR-20, Bất biến 9)
class AuditEvent(Base):
    __tablename__ = "audit_events"

    event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_id: Mapped[str] = mapped_column(String(64), nullable=False)
    before_state_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    after_state_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class AgentRun(Base):
    __tablename__ = "agent_runs"

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("conversations.conversation_id"), nullable=False
    )
    principal_id: Mapped[str] = mapped_column(
        ForeignKey("principals.principal_id"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    tokens_input: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_output: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost_estimate_usd: Mapped[str] = mapped_column(
        String(32), default="0.0", nullable=False
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    finished_at_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


# 13. Khóa chống trùng chung (PRD §6.2, FR-15, NFR-04, Bất biến 7, 8)
class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"

    record_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    principal_id: Mapped[str] = mapped_column(String(64), nullable=False)
    scope: Mapped[str] = mapped_column(
        String(64), nullable=False
    )  # messages, confirmations, decisions, retries
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response_status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "principal_id", "scope", "idempotency_key", name="uq_idempotency_scope_key"
        ),
    )
