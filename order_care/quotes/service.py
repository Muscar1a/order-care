"""Service for issuing and confirming action quotes — PRD FR-08."""

import hashlib
import secrets
import uuid
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.db.models import ActionQuote, Principal, utc_now
from order_care.eligibility.schemas import EligibilityInput
from order_care.eligibility.service import EligibilityService
from order_care.quotes.schemas import QuoteConfirmInput, QuoteCreateInput


class QuoteService:
    @staticmethod
    def calculate_quote_hash(
        order_id: str,
        principal_id: str,
        action_type: str,
        amount_centavos: int,
        reason: str,
        policy_clause_id: str,
        policy_version: str,
    ) -> str:
        payload = (
            f"{order_id}|{principal_id}|{action_type}|{amount_centavos}|"
            f"{reason.strip()}|{policy_clause_id}|{policy_version}"
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    async def supersede_quotes_for_order(
        self,
        session: AsyncSession,
        principal_id: str,
        order_id: str,
    ) -> int:
        """Đánh dấu mọi đề nghị đang 'issued' của đơn thành 'superseded'."""
        result = await session.execute(
            update(ActionQuote)
            .where(
                ActionQuote.order_id == order_id,
                ActionQuote.principal_id == principal_id,
                ActionQuote.status == "issued",
            )
            .values(status="superseded")
        )
        return result.rowcount

    async def supersede_quotes_on_intent_switch(
        self,
        session: AsyncSession,
        principal_id: str,
        order_id: str,
        new_action_type: str,
    ) -> int:
        """Vô hiệu hóa đề nghị khi khách đổi ý định sang thao tác khác trên cùng đơn."""
        result = await session.execute(
            update(ActionQuote)
            .where(
                ActionQuote.order_id == order_id,
                ActionQuote.principal_id == principal_id,
                ActionQuote.action_type != new_action_type,
                ActionQuote.status == "issued",
            )
            .values(status="superseded")
        )
        return result.rowcount

    async def create_quote(
        self,
        session: AsyncSession,
        principal: Principal,
        order_id: str,
        payload: QuoteCreateInput,
    ) -> ActionQuote:
        if principal.role != "customer":
            raise HTTPException(403, "Chỉ khách hàng mới có quyền yêu cầu đề nghị.")

        eligibility = await EligibilityService().check_action_eligibility(
            session=session,
            principal=principal,
            order_id=order_id,
            payload=EligibilityInput(action_type=payload.action_type),
        )

        if eligibility.status != "eligible":
            raise HTTPException(
                422,
                f"Đơn hàng không đủ điều kiện thực hiện: {','.join(eligibility.reason_codes)}",
            )

        now = utc_now()
        expires_at = now + timedelta(minutes=15)
        clause_id = (
            eligibility.policy_clause_ids[0]
            if eligibility.policy_clause_ids
            else "POL-DEMO"
        )

        await self.supersede_quotes_for_order(
            session=session,
            principal_id=principal.principal_id,
            order_id=order_id,
        )

        quote_hash = self.calculate_quote_hash(
            order_id=order_id,
            principal_id=principal.principal_id,
            action_type=payload.action_type,
            amount_centavos=eligibility.amount_centavos,
            reason=payload.reason,
            policy_clause_id=clause_id,
            policy_version=eligibility.policy_version,
        )

        quote = ActionQuote(
            quote_id=f"quote_{uuid.uuid4().hex[:16]}",
            order_id=order_id,
            principal_id=principal.principal_id,
            action_type=payload.action_type,
            amount_centavos=eligibility.amount_centavos,
            reason=payload.reason.strip(),
            policy_clause_id=clause_id,
            policy_version=eligibility.policy_version,
            quote_hash=quote_hash,
            confirmation_token=secrets.token_urlsafe(32),
            expires_at_utc=expires_at,
            status="issued",
            created_at_utc=now,
        )
        session.add(quote)
        await session.flush()
        return quote

    async def get_valid_quote_by_token(
        self,
        session: AsyncSession,
        principal: Principal,
        confirmation_token: str,
        expected_action_type: str | None = None,
    ) -> ActionQuote:
        stmt = select(ActionQuote).where(
            ActionQuote.confirmation_token == confirmation_token
        )
        result = await session.execute(stmt)
        quote = result.scalar_one_or_none()

        if quote is None or quote.principal_id != principal.principal_id:
            raise HTTPException(404, "Không tìm thấy đề nghị hoặc mã không hợp lệ.")

        now = utc_now()
        if quote.status != "issued" or quote.expires_at_utc < now:
            if quote.status == "issued" and quote.expires_at_utc < now:
                quote.status = "expired"
                await session.flush()
            raise HTTPException(
                409, f"Đề nghị không còn hiệu lực (trạng thái: {quote.status})."
            )

        if expected_action_type and quote.action_type != expected_action_type:
            raise HTTPException(422, "Loại hành động của đề nghị không khớp.")

        return quote

    async def confirm_quote(
        self,
        session: AsyncSession,
        principal: Principal,
        payload: QuoteConfirmInput,
    ) -> ActionQuote:
        quote = await self.get_valid_quote_by_token(
            session=session,
            principal=principal,
            confirmation_token=payload.confirmation_token,
        )
        quote.status = "confirmed"
        await session.flush()
        return quote
