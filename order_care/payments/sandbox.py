"""Bộ chuyển đổi Sandbox cho Cổng thanh toán (SandboxPaymentGateway).

Mô phỏng an toàn các giao dịch tài chính thu tiền và hoàn tiền trong môi trường kiểm thử/vận hành nội bộ.
"""

import hmac
import hashlib
import secrets
from datetime import datetime, timezone
from typing import Any

from order_care.payments.gateway import PaymentGateway, PaymentResult, RefundResult


class SandboxPaymentGateway(PaymentGateway):
    """Cổng thanh toán giả lập an toàn phục vụ nội bộ và kiểm thử."""

    def __init__(self, simulate_network_latency: bool = False):
        self._simulate_latency = simulate_network_latency
        self._transactions: dict[str, dict[str, Any]] = {}
        self._refunds: dict[str, dict[str, Any]] = {}

    @property
    def provider_name(self) -> str:
        return "sandbox"

    async def process_charge(
        self,
        order_id: str,
        amount_centavos: int,
        currency: str = "BRL",
        payment_method: str = "credit_card",
        metadata: dict[str, Any] | None = None,
    ) -> PaymentResult:
        """Xử lý thu tiền mô phỏng thành công ngay lập tức."""
        if amount_centavos <= 0:
            return PaymentResult(
                success=False,
                transaction_id="",
                amount_centavos=amount_centavos,
                currency=currency,
                status="failed",
                error_code="INVALID_AMOUNT",
                error_message="Số tiền thanh toán phải lớn hơn 0 centavos.",
            )

        txn_id = f"txn_sbx_{secrets.token_hex(8)}"
        now = datetime.now(timezone.utc)

        record = {
            "transaction_id": txn_id,
            "order_id": order_id,
            "amount_centavos": amount_centavos,
            "currency": currency,
            "payment_method": payment_method,
            "status": "succeeded",
            "timestamp": now.isoformat(),
            "metadata": metadata or {},
        }
        self._transactions[txn_id] = record

        return PaymentResult(
            success=True,
            transaction_id=txn_id,
            amount_centavos=amount_centavos,
            currency=currency,
            status="succeeded",
            gateway_reference=f"gw_ref_{secrets.token_hex(6)}",
            timestamp=now,
            raw_response=record,
        )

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

    async def verify_webhook(
        self,
        payload: bytes,
        signature: str,
        secret: str | None = None,
    ) -> bool:
        """Kiểm tra chữ ký webhook với khóa bí mật HMAC-SHA256."""
        if not signature:
            return False
        if not secret:
            # Trong môi trường sandbox kiểm thử, chấp thuận nếu signature có tiền tố test_
            return signature.startswith("sbx_test_")

        expected = hmac.new(
            secret.encode("utf-8"),
            payload,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)
