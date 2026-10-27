"""Tests for action quotes and customer confirmation — PRD FR-08, M1-06."""

import uuid
from datetime import timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient

import order_care.app as api
from order_care.auth.service import AuthService
from order_care.db.models import (
    ActionQuote,
    Order,
    OrderItem,
    PaymentComponent,
    Principal,
    Scenario,
    utc_now,
)
from order_care.quotes.schemas import QuoteConfirmInput, QuoteCreateInput
from order_care.quotes.service import QuoteService


@pytest.fixture
async def seeded_quote_order(db_session):
    suffix = uuid.uuid4().hex

    user = Principal(
        principal_id=f"p_{suffix}",
        username=f"u_{suffix}",
        password_hash="unused",
        role="customer",
        full_name="Quote Customer",
        customer_id_mapping=f"c_{suffix}",
    )

    scenario = Scenario(
        scenario_id=f"s_{suffix}",
        scenario_name="Quote fixture",
        description="Synthetic quote test data",
        source_type="synthetic",
        dataset_release_id="m1-tests-v1",
        generator_version="m1-06-v1",
        generator_seed=1,
        business_time="2018-05-17 12:00:00",
        modified_fields_json="{}",
        expected_flow="quotes",
    )

    db_session.add_all([user, scenario])
    await db_session.flush()

    # Tạo đơn chưa giao cho vận chuyển, có thể hủy tự phục vụ
    order = Order(
        order_id=f"o_{suffix}",
        customer_id=user.customer_id_mapping,
        order_status="processing",
        order_purchase_timestamp="2018-05-10 10:00:00",
        order_approved_at="2018-05-10 10:15:00",
        order_delivered_carrier_date=None,
        order_delivered_customer_date=None,
        order_estimated_delivery_date="2018-05-25 00:00:00",
        source_type="synthetic",
        is_scenario_override=True,
        dataset_release_id="m1-tests-v1",
        scenario_id=scenario.scenario_id,
        items=[
            OrderItem(
                order_item_id=1,
                product_id="prod_1",
                seller_id="seller_1",
                price_centavos=5000,
                freight_value_centavos=1000,
            ),
        ],
        payments=[
            PaymentComponent(
                payment_sequential=1,
                payment_type="credit_card",
                payment_installments=1,
                payment_value_centavos=6000,
            ),
        ],
    )

    db_session.add(order)
    await db_session.commit()

    return SimpleNamespace(
        user=user,
        order=order,
        scenario=scenario,
    )


def test_quote_hash_determinism():
    h1 = QuoteService.calculate_quote_hash(
        "o1", "p1", "cancel", 6000, "Không muốn mua nữa", "POL-08", "DEMO-1"
    )
    h2 = QuoteService.calculate_quote_hash(
        "o1", "p1", "cancel", 6000, "  Không muốn mua nữa  ", "POL-08", "DEMO-1"
    )
    h3 = QuoteService.calculate_quote_hash(
        "o1", "p1", "cancel", 5000, "Không muốn mua nữa", "POL-08", "DEMO-1"
    )
    assert h1 == h2
    assert h1 != h3


@pytest.mark.anyio
async def test_create_and_confirm_quote(db_session, seeded_quote_order):
    service = QuoteService()

    # 1. Tạo quote hợp lệ
    quote = await service.create_quote(
        session=db_session,
        principal=seeded_quote_order.user,
        order_id=seeded_quote_order.order.order_id,
        payload=QuoteCreateInput(action_type="cancel", reason="Thay đổi ý định"),
    )

    assert quote.quote_id.startswith("quote_")
    assert quote.status == "issued"
    assert quote.amount_centavos == 6000
    assert quote.confirmation_token is not None
    assert quote.expires_at_utc > utc_now()
    assert (quote.expires_at_utc - utc_now()).total_seconds() <= 900

    # 2. Xác nhận quote
    confirmed = await service.confirm_quote(
        session=db_session,
        principal=seeded_quote_order.user,
        payload=QuoteConfirmInput(confirmation_token=quote.confirmation_token),
    )
    assert confirmed.status == "confirmed"

    # 3. Xác nhận lại nhận lỗi 409
    with pytest.raises(HTTPException) as exc_info:
        await service.confirm_quote(
            session=db_session,
            principal=seeded_quote_order.user,
            payload=QuoteConfirmInput(confirmation_token=quote.confirmation_token),
        )
    assert exc_info.value.status_code == 409


@pytest.mark.anyio
async def test_quote_superseded_on_new_request(db_session, seeded_quote_order):
    service = QuoteService()

    # Tạo quote 1
    q1 = await service.create_quote(
        session=db_session,
        principal=seeded_quote_order.user,
        order_id=seeded_quote_order.order.order_id,
        payload=QuoteCreateInput(action_type="cancel", reason="Lý do 1"),
    )
    assert q1.status == "issued"

    # Tạo quote 2 cho cùng đơn
    q2 = await service.create_quote(
        session=db_session,
        principal=seeded_quote_order.user,
        order_id=seeded_quote_order.order.order_id,
        payload=QuoteCreateInput(action_type="cancel", reason="Lý do 2"),
    )
    assert q2.status == "issued"
    await db_session.refresh(q1)
    assert q1.status == "superseded"

    # Xác nhận quote 1 phải thất bại với lỗi 409
    with pytest.raises(HTTPException) as exc:
        await service.confirm_quote(
            session=db_session,
            principal=seeded_quote_order.user,
            payload=QuoteConfirmInput(confirmation_token=q1.confirmation_token),
        )
    assert exc.value.status_code == 409


@pytest.mark.anyio
async def test_quote_expiration(db_session, seeded_quote_order):
    service = QuoteService()

    quote = await service.create_quote(
        session=db_session,
        principal=seeded_quote_order.user,
        order_id=seeded_quote_order.order.order_id,
        payload=QuoteCreateInput(action_type="cancel", reason="Lý do kiểm tra"),
    )

    # Giả lập quá hạn 15 phút
    quote.expires_at_utc = utc_now() - timedelta(seconds=1)
    await db_session.flush()

    with pytest.raises(HTTPException) as exc:
        await service.confirm_quote(
            session=db_session,
            principal=seeded_quote_order.user,
            payload=QuoteConfirmInput(confirmation_token=quote.confirmation_token),
        )
    assert exc.value.status_code == 409
    await db_session.refresh(quote)
    assert quote.status == "expired"
