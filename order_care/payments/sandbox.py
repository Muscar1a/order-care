"""Sandbox cho Cổng thanh toán (SandboxPaymentGateway).

Mô phỏng an toàn giao dịch hoàn tiền trong môi trường kiểm thử/vận hành nội bộ.
"""

import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal


@dataclass
class RefundResult:
    success: bool
    refund_id: str
    order_id: str
    amount_centavos: int
    currency: str
    status: Literal["succeeded", "failed", "pending"]
    gateway_reference: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    raw_response: dict[str, Any] = field(default_factory=dict)


class SandboxPaymentGateway:
    """Cổng thanh toán giả lập an toàn phục vụ hoàn tiền."""

    def __init__(self, simulate_network_latency: bool = False):
        self._simulate_latency = simulate_network_latency
        self._refunds: dict[str, dict[str, Any]] = {}

    @property
    def provider_name(self) -> str:
        return "sandbox"

    async def process_refund(
        self,
        order_id: str,
        amount_centavos: int,
        currency: str = "BRL",
        reason: str = "customer_cancellation",
        metadata: dict[str, Any] | None = None,
    ) -> RefundResult:
        """Xử lý hoàn trả tiền mô phỏng thành công ngay lập tức."""
        if amount_centavos <= 0:
            return RefundResult(
                success=False,
                refund_id="",
                order_id=order_id,
                amount_centavos=amount_centavos,
                currency=currency,
                status="failed",
                error_code="INVALID_REFUND_AMOUNT",
                error_message="Số tiền hoàn trả phải lớn hơn 0 centavos.",
            )

        refund_id = f"rfnd_sbx_{secrets.token_hex(8)}"
        now = datetime.now(timezone.utc)

        record = {
            "refund_id": refund_id,
            "order_id": order_id,
            "amount_centavos": amount_centavos,
            "currency": currency,
            "reason": reason,
            "status": "succeeded",
            "timestamp": now.isoformat(),
            "metadata": metadata or {},
        }
        self._refunds[refund_id] = record

        return RefundResult(
            success=True,
            refund_id=refund_id,
            order_id=order_id,
            amount_centavos=amount_centavos,
            currency=currency,
            status="succeeded",
            gateway_reference=f"gw_ref_rfnd_{secrets.token_hex(6)}",
            timestamp=now,
            raw_response=record,
        )
