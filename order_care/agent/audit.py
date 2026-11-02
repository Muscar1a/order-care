"""Audit logging for agent turn executions — PRD §11.4, FR-20, M2-11."""

import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from order_care.agent.schemas import TurnExecutionAudit
from order_care.db.models import AuditEvent, Principal, utc_now

logger = logging.getLogger(__name__)


async def record_turn_audit(
    session: AsyncSession,
    principal: Principal,
    conversation_id: str,
    trace_id: str,
    audit: TurnExecutionAudit,
) -> None:
    """Ghi nhật ký kiểm toán trong giao dịch — M2-11, FR-19, FR-20."""
    try:
        audit_event = AuditEvent(
            event_id=f"evt_{uuid.uuid4().hex[:16]}",
            trace_id=trace_id,
            principal_id=principal.principal_id,
            action_type="agent_turn_execution",
            entity_type="conversation",
            entity_id=conversation_id,
            before_state=None,
            after_state=audit.to_safe_dict(),
            created_at_utc=utc_now(),
        )
        session.add(audit_event)
        await session.flush()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Lỗi ghi nhật ký kiểm toán cho lượt tác tử: %s", exc)
