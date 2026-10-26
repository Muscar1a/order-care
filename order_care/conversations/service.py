import hashlib
import json
import secrets
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.auth.guard import AccessGuard, AuthError
from order_care.db.models import Conversation, IdempotencyRecord, Message, Principal


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class IdempotencyConflictError(AuthError):
    pass


class ConversationService:
    def __init__(self, guard: AccessGuard | None = None):
        self.guard = guard or AccessGuard()

    async def create_conversation(
        self,
        session: AsyncSession,
        principal: Principal,
        selected_order_id: str | None = None,
        scenario_id: str | None = None,
    ) -> Conversation:
        if selected_order_id:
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

    async def add_message(
        self,
        session: AsyncSession,
        principal: Principal,
        conversation_id: str,
        content: str,
        sender_role: str = "customer",
        idempotency_key: str | None = None,
    ) -> Message:
        conv = await self.guard.get_accessible_conversation(
            session, principal, conversation_id
        )
        payload_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
        # 2. Kiểm tra tính chống trùng nếu có khóa
        if idempotency_key:
            stmt = select(IdempotencyRecord).where(
                IdempotencyRecord.principal_id == principal.principal_id,
                IdempotencyRecord.scope == "messages",
                IdempotencyRecord.idempotency_key == idempotency_key,
            )
            res = await session.execute(stmt)
            record = res.scalar_one_or_none()
            if record:
                if record.request_payload_hash == payload_hash:
                    # Khóa trùng và nội dung khớp: Trả về tin nhắn đã lưu trước đó
                    saved_data = json.loads(record.response_body_json)
                    msg_stmt = select(Message).where(
                        Message.message_id == saved_data.get("message_id")
                    )
                    msg_res = await session.execute(msg_stmt)
                    existing_msg = msg_res.scalar_one_or_none()
                    if existing_msg:
                        return existing_msg
                else:
                    raise IdempotencyConflictError(
                        f"Khóa chống trùng '{idempotency_key}' đã dùng cho nội dung khác."
                    )
        # 3. Tính số thứ tự tin nhắn tiếp theo trong hội thoại
        order_stmt = select(func.coalesce(func.max(Message.message_order), 0)).where(
            Message.conversation_id == conversation_id
        )
        order_res = await session.execute(order_stmt)
        current_max = order_res.scalar_one()
        next_order = current_max + 1
        # 4. Tạo tin nhắn mới
        msg_id = f"msg_{secrets.token_hex(16)}"
        now = utc_now()
        message = Message(
            message_id=msg_id,
            conversation_id=conversation_id,
            sender_role=sender_role,
            sender_id=principal.principal_id,
            content=content,
            message_order=next_order,
            created_at_utc=now,
        )
        session.add(message)
        # Cập nhật thời điểm sửa đổi của phiên hội thoại
        conv.updated_at_utc = now
        # 5. Lưu bản ghi chống trùng
        if idempotency_key:
            idemp_rec = IdempotencyRecord(
                record_id=f"idemp_{secrets.token_hex(16)}",
                principal_id=principal.principal_id,
                scope="messages",
                idempotency_key=idempotency_key,
                request_payload_hash=payload_hash,
                response_status_code=200,
                response_body_json=json.dumps(
                    {"message_id": msg_id, "message_order": next_order}
                ),
                created_at_utc=now,
            )
            session.add(idemp_rec)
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
        stmt = select(Conversation).order_by(Conversation.updated_at_utc.desc())

        if principal.role == "customer":
            stmt = stmt.where(Conversation.principal_id == principal.principal_id)

        stmt = stmt.offset(offset).limit(limit)
        result = await session.execute(stmt)
        return list(result.scalars().all())
