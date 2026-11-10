"""Unit tests for M3-02: Bilingual conversation and order selector card — PRD §4, §12, FR-24."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from order_care.app import app
from order_care.db.models import Conversation, Principal, UserSession
from order_care.orders.schemas import (
    ItemOutput,
    MoneyOutput,
    OrderOutput,
    OrderPage,
    PaymentOutput,
)


@pytest.fixture
def mock_customer():
    return Principal(
        principal_id="princ_cust_01",
        username="customer_1",
        password_hash="mock_hash",
        role="customer",
        full_name="Ana Silva",
        customer_id_mapping="cust_olist_1",
    )


@pytest.fixture
def mock_session(mock_customer):
    return UserSession(
        session_id="sess_test_123",
        session_token_hash="hash_123",
        principal_id=mock_customer.principal_id,
        csrf_token="csrf_token_secret_123",
        is_revoked=False,
    )


@pytest.fixture
def sample_order():
    return OrderOutput(
        order_id="00010242fe8c5a6d1ba2dd792cb16214",
        order_status="delivered",
        source_type="raw",
        dataset_release_id="rel_olist_01",
        scenario_id=None,
        view_mode="source_snapshot",
        business_time=datetime(2017, 9, 25, 12, 0, tzinfo=UTC),
        order_purchase_timestamp=datetime(2017, 9, 13, 8, 59, 2, tzinfo=UTC),
        order_approved_at=datetime(2017, 9, 13, 9, 10, 4, tzinfo=UTC),
        order_delivered_carrier_date=datetime(2017, 9, 19, 18, 34, 16, tzinfo=UTC),
        order_delivered_customer_date=datetime(2017, 9, 20, 23, 43, 48, tzinfo=UTC),
        order_estimated_delivery_date=datetime(2017, 9, 29, 0, 0, tzinfo=UTC),
        missing_fields=[],
        hidden_fields=[],
        data_quality="ok",
        issues=[],
        money=MoneyOutput(
            currency="BRL",
            items_total_centavos=5890,
            freight_total_centavos=1329,
            order_total_centavos=7219,
            paid_total_centavos=7219,
            difference_centavos=0,
            paid_total_brl="72.19",
            issues=[],
        ),
        items=[
            ItemOutput(
                order_item_id=1,
                product_id="prod_cool_item",
                seller_id="seller_brazil",
                price_centavos=5890,
                freight_value_centavos=1329,
            )
        ],
        payments=[
            PaymentOutput(
                payment_sequential=1,
                payment_type="credit_card",
                payment_installments=2,
                payment_value_centavos=7219,
            )
        ],
    )


@pytest.mark.anyio
async def test_orders_list_for_customer(mock_customer, mock_session, sample_order):
    """Kiểm tra danh sách đơn hàng cho khách trả về đủ trường thẻ đơn, BRL và nguồn."""
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_session_token_123"},
    ) as client:
        with (
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_session, mock_customer)),
            ),
            patch(
                "order_care.orders.service.OrderService.list_orders",
                AsyncMock(
                    return_value=OrderPage(orders=[sample_order], next_cursor=None)
                ),
            ),
        ):
            res = await client.get("/orders?limit=20")
            assert res.status_code == 200
            data = res.json()
            assert "orders" in data
            assert len(data["orders"]) == 1
            ord_data = data["orders"][0]
            assert ord_data["order_id"] == sample_order.order_id
            assert ord_data["source_type"] == "raw"
            assert ord_data["order_status"] == "delivered"
            assert ord_data["money"]["currency"] == "BRL"
            assert ord_data["money"]["order_total_centavos"] == 7219
            assert len(ord_data["items"]) == 1
            assert ord_data["items"][0]["price_centavos"] == 5890


@pytest.mark.anyio
async def test_order_detail_missing_fields_and_synthetic_source(
    mock_customer, mock_session
):
    """Kiểm tra thẻ đơn hàng nhận diện trường thiếu và nguồn mô phỏng synthetic."""
    synthetic_order = OrderOutput(
        order_id="synth_ord_delayed_099",
        order_status="shipped",
        source_type="synthetic",
        dataset_release_id="rel_synth_01",
        scenario_id="scen_delay_7d",
        view_mode="scenario",
        business_time=datetime(2017, 10, 10, 12, 0, tzinfo=UTC),
        order_purchase_timestamp=datetime(2017, 9, 20, 10, 0, tzinfo=UTC),
        order_approved_at=datetime(2017, 9, 20, 10, 30, tzinfo=UTC),
        order_delivered_carrier_date=datetime(2017, 9, 22, 14, 0, tzinfo=UTC),
        order_delivered_customer_date=None,  # Missing / pending delivery
        order_estimated_delivery_date=datetime(2017, 9, 28, 0, 0, tzinfo=UTC),
        missing_fields=["order_delivered_customer_date"],
        hidden_fields=[],
        data_quality="ok",
        issues=["delayed_past_estimated"],
        money=MoneyOutput(
            currency="BRL",
            items_total_centavos=12000,
            freight_total_centavos=1500,
            order_total_centavos=13500,
            paid_total_centavos=13500,
            difference_centavos=0,
            paid_total_brl="135.00",
            issues=[],
        ),
        items=[],
        payments=[],
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_session_token_123"},
    ) as client:
        with (
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_session, mock_customer)),
            ),
            patch(
                "order_care.orders.service.OrderService.get_order",
                AsyncMock(return_value=synthetic_order),
            ),
        ):
            res = await client.get("/orders/synth_ord_delayed_099")
            assert res.status_code == 200
            data = res.json()
            assert data["source_type"] == "synthetic"
            assert data["scenario_id"] == "scen_delay_7d"
            assert data["order_delivered_customer_date"] is None
            assert "order_delivered_customer_date" in data["missing_fields"]


@pytest.mark.anyio
async def test_create_conversation_binds_order(mock_customer, mock_session):
    """Kiểm tra tạo hội thoại mới gắn mã đơn hàng đã chọn."""
    mock_conv = Conversation(
        conversation_id="conv_bind_123",
        principal_id=mock_customer.principal_id,
        selected_order_id="00010242fe8c5a6d1ba2dd792cb16214",
        scenario_id=None,
        created_at_utc=datetime.now(UTC),
        updated_at_utc=datetime.now(UTC),
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_session_token_123"},
    ) as client:
        with (
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_session, mock_customer)),
            ),
            patch(
                "order_care.app.conversations.create_conversation",
                AsyncMock(return_value=mock_conv),
            ),
        ):
            res = await client.post(
                "/conversations",
                json={"selected_order_id": "00010242fe8c5a6d1ba2dd792cb16214"},
                headers={"X-CSRF-Token": mock_session.csrf_token},
            )
            assert res.status_code == 201
            data = res.json()
            assert data["conversation_id"] == "conv_bind_123"
            assert data["selected_order_id"] == "00010242fe8c5a6d1ba2dd792cb16214"
