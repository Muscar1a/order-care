"""Phân hệ thanh toán và hoàn tiền Order Care."""

from order_care.payments.sandbox import RefundResult, SandboxPaymentGateway

_default_gateway = SandboxPaymentGateway()


def get_payment_gateway() -> SandboxPaymentGateway:
    """Trả về phiên bản cổng thanh toán trực tiếp."""
    return _default_gateway


__all__ = [
    "RefundResult",
    "SandboxPaymentGateway",
    "get_payment_gateway",
]
