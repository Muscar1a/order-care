"""Tests for cancellation action requests — PRD FR-10, M1-08."""

import secrets
import uuid
from datetime import timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from order_care.actions.service import ActionService
from order_care.db.models import (
    ActionQuote,
    Order,
    OrderItem,
    PaymentComponent,
    Principal,
    Scenario,
    utc_now,
)
from order_care.quotes.schemas import QuoteCreateInput
from order_care.quotes.service import QuoteService


@pytest.fixture
async def seeded_cancel_order(db_session):
    suffix = uuid.uuid4().hex

    user = Principal(
        principal_id=f"p_{suffix}",
        username=f"u_{suffix}",
        password_hash="unused",
        role="customer",
        full_name="Cancel Customer",
        customer_id_mapping=f"c_{suffix}",
    )

    scenario = Scenario(
        scenario_id=f"s_{suffix}",
        scenario_name="Cancel fixture",
        description="Synthetic cancel test data",
        source_type="synthetic",
        dataset_release_id="m1-tests-v1",
        generator_version="m1-08-v1",
        generator_seed=1,
        business_time="2018-05-17 12:00:00",
        modified_fields_json="{}",
        expected_flow="cancel",
    )

    db_session.add_all([user, scenario])
    await db_session.flush()

    # Đơn có thể hủy (chưa bàn giao)
    order = Order(
        order_id=f"o_cancel_{suffix}",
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
                price_centavos=10000,
                freight_value_centavos=2000,
            ),
        ],
        payments=[
            PaymentComponent(
                payment_sequential=1,
                payment_type="credit_card",
                payment_installments=1,
                payment_value_centavos=12000,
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


@pytest.mark.anyio
async def test_create_cancel_request_success(db_session, seeded_cancel_order):
    quote_service = QuoteService()
    action_service = ActionService()

    # 1. Cấp quote
    quote = await quote_service.create_quote(
        session=db_session,
        principal=seeded_cancel_order.user,
        order_id=seeded_cancel_order.order.order_id,
        payload=QuoteCreateInput(action_type="cancel", reason="Đặt nhầm sản phẩm"),
    )
    assert quote.status == "issued"

    # 2. Tạo action request hủy bằng confirmation token
    req = await action_service.create_cancel_request(
        session=db_session,
        principal=seeded_cancel_order.user,
        confirmation_token=quote.confirmation_token,
    )

    assert req.request_id.startswith("req_")
    assert req.order_id == seeded_cancel_order.order.order_id
    assert req.action_type == "cancel"
    assert req.status == "pending_approval"
    assert req.is_active is True
    assert req.amount_centavos == 12000

    # Quote chuyển sang confirmed
    await db_session.refresh(quote)
    assert quote.status == "confirmed"


@pytest.mark.anyio
async def test_create_cancel_request_conflict_on_active(
    db_session, seeded_cancel_order
):
    quote_service = QuoteService()
    action_service = ActionService()

    # Cấp quote 1 hợp lệ
    q1 = await quote_service.create_quote(
        session=db_session,
        principal=seeded_cancel_order.user,
        order_id=seeded_cancel_order.order.order_id,
        payload=QuoteCreateInput(action_type="cancel", reason="Lý do 1"),
    )

    # Giả lập quote 2 đã cấp trước từ phiên song song
    q2 = ActionQuote(
        quote_id=f"quote_{uuid.uuid4().hex[:16]}",
        order_id=seeded_cancel_order.order.order_id,
        principal_id=seeded_cancel_order.user.principal_id,
        action_type="cancel",
        amount_centavos=12000,
        reason="Lý do 2",
        policy_clause_id="CANC-01",
        policy_version="DEMO-1",
        quote_hash="dummy_hash",
        confirmation_token=secrets.token_urlsafe(32),
        expires_at_utc=utc_now() + timedelta(minutes=15),
        status="issued",
        created_at_utc=utc_now(),
    )
    db_session.add(q2)
    await db_session.flush()

    # Tạo request 1 thành công
    await action_service.create_cancel_request(
        session=db_session,
        principal=seeded_cancel_order.user,
        confirmation_token=q1.confirmation_token,
    )

    # Cố tạo tiếp request thứ 2 khi request 1 đang active -> 409
    with pytest.raises(HTTPException) as exc:
        await action_service.create_cancel_request(
            session=db_session,
            principal=seeded_cancel_order.user,
            confirmation_token=q2.confirmation_token,
        )
    assert exc.value.status_code == 409


@pytest.mark.anyio
async def test_create_cancel_request_on_shipped_order_rejected(
    db_session, seeded_cancel_order
):
    quote_service = QuoteService()
    action_service = ActionService()

    # Đổi trạng thái đơn thành shipped
    seeded_cancel_order.order.order_status = "shipped"
    seeded_cancel_order.order.order_delivered_carrier_date = "2018-05-12 10:00:00"
    await db_session.commit()

    # Thử tạo quote hủy sẽ bị EligibilityService từ chối ngay ở bước quote (422)
    with pytest.raises(HTTPException) as exc:
        await quote_service.create_quote(
            session=db_session,
            principal=seeded_cancel_order.user,
            order_id=seeded_cancel_order.order.order_id,
            payload=QuoteCreateInput(action_type="cancel", reason="Muốn hủy"),
        )
    assert exc.value.status_code == 422
