"""Audit logging for agent turn executions — PRD §11.4, FR-20, M2-11."""

import json
import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from order_care.agent.schemas import TurnExecutionAudit
from order_care.db.models import AgentRun, AuditEvent, Principal, utc_now

logger = logging.getLogger(__name__)


async def record_turn_audit(
    session: AsyncSession,
    principal: Principal,
    conversation_id: str,
    trace_id: str,
    audit: TurnExecutionAudit,
) -> None:
    """Ghi nhật ký kiểm toán và lần chạy tác tử trong giao dịch — M2-11, FR-19, FR-20."""
    try:
        now = utc_now()
        safe_data = audit.to_safe_dict()
        audit_event = AuditEvent(
            event_id=f"evt_{uuid.uuid4().hex[:16]}",
            trace_id=trace_id,
            actor_id=principal.principal_id,
            actor_role=principal.role,
            action="agent_turn_execution",
            target_type="conversation",
            target_id=conversation_id,
            before_state_json=None,
            after_state_json=json.dumps(safe_data, ensure_ascii=False),
            created_at_utc=now,
        )
        session.add(audit_event)

        agent_run = AgentRun(
            run_id=f"run_{uuid.uuid4().hex[:16]}",
            trace_id=trace_id,
            conversation_id=conversation_id,
            principal_id=principal.principal_id,
            status=audit.status,
            tokens_input=audit.total_input_tokens,
            tokens_output=audit.total_output_tokens,
            cost_estimate_usd=str(
                round(
                    (audit.total_input_tokens * 0.15 + audit.total_output_tokens * 0.60)
                    / 1_000_000,
                    6,
                )
            ),
            error_message="; ".join(audit.error_codes) if audit.error_codes else None,
            started_at_utc=now,
            finished_at_utc=now,
        )
        session.add(agent_run)

        await session.flush()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Lỗi ghi nhật ký kiểm toán cho lượt tác tử: %s", exc)
