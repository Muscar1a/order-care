"""Kiểm thử Cổng thanh toán Sandbox (SandboxPaymentGateway)."""

import pytest

from order_care.payments import SandboxPaymentGateway, get_payment_gateway


@pytest.mark.anyio
async def test_sandbox_refund_success():
    gw = SandboxPaymentGateway()
    res = await gw.process_refund(
        order_id="ord_test_rfnd",
        amount_centavos=5000,
        reason="customer_cancel",
    )
    assert res.success is True
    assert res.status == "succeeded"
    assert res.amount_centavos == 5000
    assert res.refund_id.startswith("rfnd_sbx_")


@pytest.mark.anyio
async def test_sandbox_refund_invalid_amount():
    gw = SandboxPaymentGateway()
    res = await gw.process_refund(
        order_id="ord_test_rfnd_inv",
        amount_centavos=-100,
    )
    assert res.success is False
    assert res.status == "failed"
    assert res.error_code == "INVALID_REFUND_AMOUNT"


def test_payment_gateway_instance():
    gw = get_payment_gateway()
    assert isinstance(gw, SandboxPaymentGateway)
    assert gw.provider_name == "sandbox"
