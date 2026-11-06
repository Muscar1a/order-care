"""Giao diện trừu tượng Cổng thanh toán (Payment Gateway Abstraction).

Hỗ trợ xử lý thanh toán, giải tỏa tiền và hoàn tiền theo mô hình Adapter.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal


@dataclass
class PaymentResult:
    success: bool
    transaction_id: str
    amount_centavos: int
    currency: str
    status: Literal["succeeded", "failed", "pending"]
    gateway_reference: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    raw_response: dict[str, Any] = field(default_factory=dict)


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


class PaymentGateway(ABC):
    """Lớp cơ sở trừu tượng cho mọi cổng thanh toán trong hệ thống."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Tên nhà cung cấp cổng thanh toán (ví dụ: sandbox, stripe, vnpay)."""
        pass

    @abstractmethod
    async def process_charge(
        self,
        order_id: str,
        amount_centavos: int,
        currency: str = "BRL",
        payment_method: str = "credit_card",
        metadata: dict[str, Any] | None = None,
    ) -> PaymentResult:
        """Xử lý thu tiền cho đơn hàng."""
        pass

    @abstractmethod
    async def process_refund(
        self,
        order_id: str,
        amount_centavos: int,
        currency: str = "BRL",
        reason: str = "customer_cancellation",
        metadata: dict[str, Any] | None = None,
    ) -> RefundResult:
        """Xử lý hoàn tiền cho đơn hàng."""
        pass

    @abstractmethod
    async def verify_webhook(
        self,
        payload: bytes,
        signature: str,
        secret: str | None = None,
    ) -> bool:
        """Xác thực chữ ký webhook từ nhà cung cấp cổng thanh toán."""
        pass
