"""Nhà máy khởi tạo Cổng thanh toán (Payment Gateway Factory)."""

import os
from typing import Optional

from order_care.payments.gateway import PaymentGateway
from order_care.payments.sandbox import SandboxPaymentGateway

_cached_gateway: Optional[PaymentGateway] = None


def get_payment_gateway() -> PaymentGateway:
    """Trả về cổng thanh toán theo biến môi trường PAYMENT_GATEWAY_PROVIDER."""
    global _cached_gateway
    if _cached_gateway is not None:
        return _cached_gateway

    provider = os.getenv("PAYMENT_GATEWAY_PROVIDER", "sandbox").lower()

    if provider == "sandbox":
        _cached_gateway = SandboxPaymentGateway()
    else:
        # Dự phòng mở rộng các cổng khác (stripe, vnpay, momo)
        _cached_gateway = SandboxPaymentGateway()

    return _cached_gateway


def reset_payment_gateway() -> None:
    """Xóa cổng thanh toán đã đệm (dùng trong kiểm thử)."""
    global _cached_gateway
    _cached_gateway = None
