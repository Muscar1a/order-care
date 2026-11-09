import hashlib
import json
import secrets
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.auth.guard import (
    AccessGuard,
    AuthError,
    PermissionDeniedError,
    ResourceNotFoundError,
)
from order_care.db.models import (
    Conversation,
    IdempotencyRecord,
    Message,
    Principal,
    Scenario,
)
from order_care.quotes.service import QuoteService


def utc_now() -> datetime:
    return datetime.now(UTC)


class IdempotencyConflictError(AuthError):
    pass


class ConversationInputError(ValueError):
    pass


class ConversationService:
    """Caller owns the transaction and commits before reporting success."""

    def __init__(
        self,
        guard: AccessGuard | None = None,
        quote_service: QuoteService | None = None,
    ):
        self.guard = guard or AccessGuard()
        self.quote_service = quote_service or QuoteService()

    async def create_conversation(
        self,
        session: AsyncSession,
        principal: Principal,
        selected_order_id: str | None = None,
        scenario_id: str | None = None,
    ) -> Conversation:
        if principal.role != "customer":
            raise PermissionDeniedError("Chỉ khách hàng được tạo hội thoại.")
        if scenario_id is not None and await session.get(Scenario, scenario_id) is None:
            raise ResourceNotFoundError("Không tìm thấy tình huống.")
        if selected_order_id is not None:
            await self.guard.get_accessible_order(session, principal, selected_order_id)

        conv_id = f"conv_{secrets.token_hex(16)}"
        now = utc_now()

        conversation = Conversation(
            conversation_id=conv_id,
            principal_id=principal.principal_id,
            selected_order_id=selected_order_id,
            scenario_id=scenario_id,
            created_at_utc=now,
            updated_at_utc=now,
        )
        session.add(conversation)
        await session.flush()
        return conversation

    async def set_selected_order(
        self,
        session: AsyncSession,
        principal: Principal,
        conversation_id: str,
        order_id: str | None,
    ) -> Conversation:
        """Cập nhật đơn được chọn và vô hiệu hóa đề nghị của đơn trước nếu đổi đơn."""
        conv = await self.guard.get_accessible_conversation(
            session, principal, conversation_id
        )
        old_order_id = conv.selected_order_id

        if order_id is not None:
            await self.guard.get_accessible_order(session, principal, order_id)

        if old_order_id and old_order_id != order_id:
            await self.quote_service.supersede_quotes_for_order(
                session, principal.principal_id, old_order_id
            )

        conv.selected_order_id = order_id
        conv.updated_at_utc = utc_now()
        await session.flush()
        return conv

    async def add_message(
        self,
        session: AsyncSession,
        principal: Principal,
        conversation_id: str,
        content: str,
        *,
        idempotency_key: str,
    ) -> Message:
        if principal.role != "customer":
            raise PermissionDeniedError("Chỉ khách hàng được gửi tin nhắn.")
        if not content.strip() or len(content) > 4000:
            raise ConversationInputError("Tin nhắn phải có từ 1 đến 4.000 ký tự.")
        if not idempotency_key.strip() or len(idempotency_key) > 128:
            raise ConversationInputError("Khóa chống trùng không hợp lệ.")

        # Account lock serializes the account-wide idempotency keys before conversation locks.
        owner_id = await session.scalar(
            select(Principal.principal_id)
            .where(
                Principal.principal_id == principal.principal_id,
                Principal.role == "customer",
            )
            .with_for_update()
        )
        if owner_id is None:
            raise PermissionDeniedError("Tài khoản không có quyền gửi tin.")

        conv = await session.scalar(
            select(Conversation)
            .where(
                Conversation.conversation_id == conversation_id,
                Conversation.principal_id == owner_id,
            )
            .with_for_update()
        )
        if conv is None:
            raise ResourceNotFoundError("Không tìm thấy hội thoại.")

        payload_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
        record = await session.scalar(
            select(IdempotencyRecord).where(
                IdempotencyRecord.principal_id == owner_id,
                IdempotencyRecord.scope == "messages",
                IdempotencyRecord.idempotency_key == idempotency_key,
            )
        )
        if record is not None:
            saved_data = json.loads(record.response_body_json)
            message = await session.get(Message, saved_data["message_id"])
            if message is None:
                raise RuntimeError("Bản ghi chống trùng thiếu tin nhắn.")
            if (
                record.request_payload_hash != payload_hash
                or message.conversation_id != conversation_id
                or message.sender_id != owner_id
                or message.sender_role != "customer"
                or message.content != content
            ):
                raise IdempotencyConflictError(
                    "Khóa chống trùng đã dùng cho yêu cầu khác."
                )
            return message

        current_max = await session.scalar(
            select(func.coalesce(func.max(Message.message_order), 0)).where(
                Message.conversation_id == conversation_id
            )
        )
        next_order = current_max + 1
        msg_id = f"msg_{secrets.token_hex(16)}"
        now = utc_now()
        message = Message(
            message_id=msg_id,
            conversation_id=conversation_id,
            sender_role="customer",
            sender_id=owner_id,
            content=content,
            message_order=next_order,
            created_at_utc=now,
        )
        session.add(message)
        conv.updated_at_utc = now
        session.add(
            IdempotencyRecord(
                record_id=f"idemp_{secrets.token_hex(16)}",
                principal_id=owner_id,
                scope="messages",
                idempotency_key=idempotency_key,
                request_payload_hash=payload_hash,
                response_status_code=200,
                response_body_json=json.dumps(
                    {"message_id": msg_id, "message_order": next_order}
                ),
                created_at_utc=now,
            )
        )
        await session.flush()
        return message

    async def get_history(
        self,
        session: AsyncSession,
        principal: Principal,
        conversation_id: str,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[Message]:
        await self.guard.get_accessible_conversation(
            session, principal, conversation_id
        )

        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.message_order.asc())
            .offset(offset)
        )
        if limit is not None:
            stmt = stmt.limit(limit)

        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def list_conversation(
        self,
        session: AsyncSession,
        principal: Principal,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Conversation]:
        self.guard.assert_can_read_resources(principal)
        stmt = select(Conversation).order_by(Conversation.updated_at_utc.desc())

        if principal.role == "customer":
            stmt = stmt.where(Conversation.principal_id == principal.principal_id)

        stmt = stmt.offset(offset).limit(limit)
        result = await session.execute(stmt)
        return list(result.scalars().all())
