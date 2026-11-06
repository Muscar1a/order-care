"""Kiểm thử Cổng thanh toán trừu tượng (PaymentGateway & SandboxPaymentGateway)."""

import pytest

from order_care.payments import SandboxPaymentGateway, get_payment_gateway


@pytest.mark.anyio
async def test_sandbox_charge_success():
    gw = SandboxPaymentGateway()
    res = await gw.process_charge(
        order_id="ord_test_chg",
        amount_centavos=10500,
        currency="BRL",
        payment_method="credit_card",
    )
    assert res.success is True
    assert res.status == "succeeded"
    assert res.amount_centavos == 10500
    assert res.transaction_id.startswith("txn_sbx_")


@pytest.mark.anyio
async def test_sandbox_charge_invalid_amount():
    gw = SandboxPaymentGateway()
    res = await gw.process_charge(
        order_id="ord_test_chg_inv",
        amount_centavos=0,
    )
    assert res.success is False
    assert res.status == "failed"
    assert res.error_code == "INVALID_AMOUNT"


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


@pytest.mark.anyio
async def test_sandbox_webhook_verification():
    gw = SandboxPaymentGateway()
    assert await gw.verify_webhook(b"payload", "sbx_test_signature") is True
    assert await gw.verify_webhook(b"payload", "") is False


def test_payment_gateway_factory():
    gw = get_payment_gateway()
    assert gw.provider_name == "sandbox"
