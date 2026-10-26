import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

import order_care.app as api
from order_care.auth.guard import PermissionDeniedError, ResourceNotFoundError
from order_care.auth.service import AuthService
from order_care.db.models import (
    DatasetRelease,
    Order,
    OrderItem,
    PaymentComponent,
    Principal,
    Scenario,
)
from order_care.orders.service import OrderContextError, OrderService, summarize_money


def test_money():
    items = [
        SimpleNamespace(price_centavos=10000, freight_value_centavos=1000),
        SimpleNamespace(price_centavos=20000, freight_value_centavos=2000),
    ]
    payments = [
        SimpleNamespace(
            payment_value_centavos=12000,
            payment_installments=3,
            payment_type="credit_card",
        ),
        SimpleNamespace(
            payment_value_centavos=21000, payment_installments=5, payment_type="voucher"
        ),
    ]
    result = summarize_money(items, payments)
    assert result.order_total_centavos == result.paid_total_centavos == 33000
    assert result.paid_total_brl == "BRL 330.00"
    assert result.issues == []
    assert summarize_money([], payments).order_total_centavos is None
    assert summarize_money(items, []).paid_total_centavos is None

    payments[0].payment_value_centavos += 1
    result = summarize_money(items, payments)
    assert result.difference_centavos == 1
    assert result.issues == ["amount_mismatch"]
    payments[0].payment_value_centavos = -1
    result = summarize_money(items, payments)
    assert result.paid_total_centavos is None
    assert "invalid_amounts" in result.issues
    assert (
        summarize_money(
            [], [SimpleNamespace(payment_value_centavos=0, payment_type="boleto")]
        ).paid_total_brl
        == "BRL 0.00"
    )

    payments[0].payment_type = "unknown"
    assert "unsupported_payment_type" in summarize_money(items, payments).issues


@pytest.fixture
async def sample(db_session):
    suffix = uuid.uuid4().hex
    owner = Principal(
        principal_id=f"p_{suffix}",
        username=f"u_{suffix}",
        password_hash="unused",
        full_name="Customer",
        role="customer",
        customer_id_mapping=f"c_{suffix}",
    )
    scenario = Scenario(
        scenario_id=f"s_{suffix}",
        scenario_name="Order read fixture",
        description="Synthetic data for API tests",
        source_type="synthetic",
        dataset_release_id="m1-tests-v1",
        generator_version="m1-04-v1",
        generator_seed=1,
        business_time="2018-05-10 12:00:00",
        modified_fields_json="{}",
        expected_flow="order_lookup",
    )
    db_session.add_all([owner, scenario])
    await db_session.flush()
    orders = [
        Order(
            order_id=f"{suffix}_{letter}",
            customer_id=owner.customer_id_mapping if letter != "z" else "other",
            order_status="shipped",
            order_purchase_timestamp="2018-05-01 10:00:00",
            order_approved_at="2018-05-02 10:00:00",
            order_delivered_carrier_date="2018-05-03 10:00:00",
            order_delivered_customer_date="2018-05-12 10:00:00",
            order_estimated_delivery_date="2018-05-15 00:00:00",
            source_type="synthetic",
            dataset_release_id="m1-tests-v1",
            scenario_id=scenario.scenario_id,
            is_scenario_override=True,
            items=[
                OrderItem(
                    order_item_id=1,
                    product_id="product",
                    seller_id="seller",
                    price_centavos=10000,
                    freight_value_centavos=1000,
                ),
                OrderItem(
                    order_item_id=2,
                    product_id="product2",
                    seller_id="seller2",
                    price_centavos=20000,
                    freight_value_centavos=2000,
                ),
            ],
            payments=[
                PaymentComponent(
                    payment_sequential=1,
                    payment_type="credit_card",
                    payment_installments=4,
                    payment_value_centavos=11000,
                ),
                PaymentComponent(
                    payment_sequential=2,
                    payment_type="voucher",
                    payment_installments=1,
                    payment_value_centavos=22000,
                ),
            ],
        )
        for letter in ("a", "b", "c", "z")
    ]
    db_session.add_all(orders)
    await db_session.commit()
    return owner, orders, scenario


@pytest.mark.anyio
async def test_pagination_and_ownership(db_session, sample):
    owner, orders, _ = sample
    service = OrderService()
    first = await service.list_orders(db_session, owner, limit=2)
    second = await service.list_orders(
        db_session, owner, limit=2, after=first.next_cursor
    )
    assert [o.order_id for o in first.orders + second.orders] == [
        o.order_id for o in orders[:3]
    ]
    assert first.next_cursor == orders[1].order_id
    assert second.next_cursor is None
    for order_id in (orders[3].order_id, "nonexistent"):
        with pytest.raises(ResourceNotFoundError, match="Không tìm thấy đơn hàng."):
            await service.get_order(db_session, owner, order_id)
    owner.role = "support_agent"
    with pytest.raises(PermissionDeniedError):
        await service.list_orders(db_session, owner)
    owner.role = "customer"
    owner.customer_id_mapping = None
    with pytest.raises(PermissionDeniedError):
        await service.list_orders(db_session, owner)


@pytest.mark.anyio
async def test_context_missing_data_and_snapshot(db_session, sample):
    owner, orders, scenario = sample
    service = OrderService()
    order = orders[0]
    result = await service.get_order(db_session, owner, order.order_id)
    assert result.scenario_id == scenario.scenario_id
    assert result.source_type == "synthetic"
    assert result.business_time.isoformat() == "2018-05-10T12:00:00-03:00"
    assert result.order_delivered_customer_date is None
    assert result.hidden_fields == ["order_delivered_customer_date"]
    assert result.order_estimated_delivery_date.day == 15

    order.order_status = "delivered"
    result = await service.get_order(db_session, owner, order.order_id)
    assert result.order_status is None
    assert "status_after_business_time" in result.issues

    # A source snapshot must not receive the scenario's time filter.
    order.is_scenario_override = False
    order.source_type = "raw"
    order.scenario_id = None
    await db_session.flush()
    snapshot = await service.get_order(db_session, owner, order.order_id)
    assert snapshot.order_status == "delivered"
    assert snapshot.order_delivered_customer_date.day == 12
    assert snapshot.source_type == "raw"
    assert snapshot.scenario_id is None
    order.source_type = None
    order.dataset_release_id = None
    await db_session.flush()
    result = await service.get_order(db_session, owner, order.order_id)
    assert result.view_mode == "source_snapshot"
    assert result.order_status == "delivered"
    assert result.order_delivered_customer_date.day == 12
    assert result.source_type == "unknown"
    assert result.data_quality == "needs_review"
    assert "source_type" in result.missing_fields

    order.payments.clear()
    order.order_approved_at = "bad timestamp"
    await db_session.flush()
    result = await service.get_order(db_session, owner, order.order_id)
    assert result.money.paid_total_centavos is None
    assert "missing_payments" in result.issues
    assert "invalid_timestamp:order_approved_at" in result.issues
    assert order.order_delivered_customer_date == "2018-05-12 10:00:00"

    order.is_scenario_override = True
    with pytest.raises(OrderContextError):
        await service.get_order(db_session, owner, order.order_id)
    order.source_type = "synthetic"
    order.scenario_id = scenario.scenario_id
    order.dataset_release_id = "m1-tests-v1"
    order.order_purchase_timestamp = "2018-05-11 10:00:00"
    await db_session.flush()
    with pytest.raises(OrderContextError):
        await service.get_order(db_session, owner, order.order_id)
    order.order_purchase_timestamp = "2018-05-01 10:00:00"
    scenario.business_time = "invalid"
    await db_session.flush()
    with pytest.raises(OrderContextError):
        await service.get_order(db_session, owner, order.order_id)


@pytest.fixture
async def order_api(test_engine, db_session, sample, monkeypatch):
    owner, orders, _ = sample
    user_session, token = await AuthService().create_session(
        db_session, owner.principal_id
    )
    await db_session.commit()
    factory = async_sessionmaker(test_engine, expire_on_commit=False, autoflush=False)

    @asynccontextmanager
    async def scope():
        async with factory() as session, session.begin():
            yield session

    monkeypatch.setattr(api, "transaction_scope", scope)
    async with AsyncClient(
        transport=ASGITransport(app=api.app), base_url="http://test"
    ) as client:
        client.cookies.set("order_care_session", token)
        yield client, owner, orders, user_session


@pytest.mark.anyio
async def test_api(order_api, db_session):
    client, _, orders, _ = order_api
    response = await client.get("/orders", params={"limit": 2})
    assert response.status_code == 200
    assert len(response.json()["orders"]) == 2
    for params in ({"limit": 0}, {"limit": 101}, {"after": ""}):
        assert (await client.get("/orders", params=params)).status_code == 422
    own = await client.get(f"/orders/{orders[0].order_id}")
    assert own.status_code == 200
    assert own.json()["money"]["paid_total_centavos"] == 33000
    assert own.json()["money"]["order_total_centavos"] == 33000
    forged = await client.get(
        f"/orders/{orders[0].order_id}",
        params={"business_time": "2030-01-01T00:00:00Z"},
    )
    assert forged.json()["business_time"] == own.json()["business_time"]
    other = await client.get(f"/orders/{orders[3].order_id}")
    absent = await client.get("/orders/nonexistent")
    assert other.status_code == absent.status_code == 404
    assert other.json() == absent.json()

    stored = await db_session.scalar(
        select(Order)
        .where(Order.order_id == orders[0].order_id)
        .execution_options(populate_existing=True)
    )
    assert stored.order_delivered_customer_date == "2018-05-12 10:00:00"


@pytest.mark.anyio
async def test_milestone_anomaly_remains_flagged_after_mask(db_session, sample):
    owner, orders, _ = sample
    orders[0].order_approved_at = "2018-05-11 10:00:00"
    await db_session.flush()
    result = await OrderService().get_order(db_session, owner, orders[0].order_id)
    assert "order_approved_at" in result.hidden_fields
    assert "invalid_milestone_order" in result.issues
    assert result.data_quality == "needs_review"


def test_order_total_does_not_depend_on_payment_rows():
    item = SimpleNamespace(price_centavos=10000, freight_value_centavos=1000)
    result = summarize_money([item], [])
    assert result.order_total_centavos == 11000
    assert result.paid_total_centavos is None
    assert result.difference_centavos is None


@pytest.mark.parametrize("field", ["price_centavos", "freight_value_centavos"])
def test_negative_item_amount_does_not_crash(field):
    item = SimpleNamespace(price_centavos=10000, freight_value_centavos=1000)
    setattr(item, field, -1)
    payment = SimpleNamespace(payment_value_centavos=11000, payment_type="credit_card")
    result = summarize_money([item], [payment])
    assert result.order_total_centavos is None
    assert "invalid_amounts" in result.issues


def test_order_routes_are_registered():
    paths = {route.path for route in api.app.routes}
    assert {"/orders", "/orders/{order_id}"} <= paths


def test_response_declares_correct_timezone():
    from order_care.orders.schemas import OrderOutput

    assert (
        OrderOutput.model_fields["naive_timestamp_timezone"].default
        == "America/Sao_Paulo"
    )


@pytest.mark.anyio
@pytest.mark.parametrize("state", ["missing", "invalid", "expired", "revoked"])
async def test_api_requires_valid_session(order_api, db_session, state):
    client, _, orders, user_session = order_api
    if state == "missing":
        client.cookies.clear()
    elif state == "invalid":
        client.cookies.set("order_care_session", "invalid-token")
    elif state == "expired":
        user_session.expires_at_utc = datetime.now(timezone.utc) - timedelta(seconds=1)
    else:
        user_session.is_revoked = True
    await db_session.commit()
    for path in ("/orders", f"/orders/{orders[0].order_id}"):
        assert (await client.get(path)).status_code == 401


@pytest.mark.anyio
@pytest.mark.parametrize("role", ["support_agent", "operator", "approver", "unknown"])
async def test_api_customer_endpoints_reject_other_roles(order_api, db_session, role):
    client, owner, orders, _ = order_api
    owner.role = role
    await db_session.commit()
    for path in ("/orders", f"/orders/{orders[0].order_id}"):
        assert (await client.get(path)).status_code == 403


@pytest.mark.anyio
async def test_api_cannot_override_owner_and_can_page_to_end(order_api, db_session):
    client, owner, orders, _ = order_api
    found = []
    cursor = None
    for _ in range(3):
        params = {"limit": 1, "customer_id": "other", "principal_id": "other"}
        if cursor:
            params["after"] = cursor
        response = await client.get("/orders", params=params)
        assert response.status_code == 200
        body = response.json()
        found.extend(order["order_id"] for order in body["orders"])
        cursor = body["next_cursor"]
    assert found == [order.order_id for order in orders[:3]]
    assert cursor is None
    empty = await client.get("/orders", params={"after": orders[-1].order_id})
    assert empty.json() == {"orders": [], "next_cursor": None}
    owner.customer_id_mapping = f"empty_{uuid.uuid4().hex}"
    await db_session.commit()
    assert (await client.get("/orders")).json() == {"orders": [], "next_cursor": None}
    owner.customer_id_mapping = None
    await db_session.commit()
    assert (await client.get("/orders")).status_code == 403


@pytest.mark.anyio
@pytest.mark.parametrize(
    "problem", ["missing_scenario", "invalid_time", "wrong_release", "wrong_source"]
)
async def test_api_invalid_scenario_returns_503(order_api, db_session, sample, problem):
    client, _, orders, _ = order_api
    _, _, scenario = sample
    if problem == "missing_scenario":
        orders[0].scenario_id = None
    elif problem == "invalid_time":
        scenario.business_time = "invalid"
    elif problem == "wrong_release":
        release_id = f"release_{uuid.uuid4().hex}"
        db_session.add(
            DatasetRelease(
                release_id=release_id,
                dataset_name="m1-04-other-fixture",
                version="1",
                license="synthetic",
                manifest_sha256="0" * 64,
                report_json='{"source_type":"synthetic"}',
            )
        )
        await db_session.flush()
        orders[0].dataset_release_id = release_id
    else:
        scenario.source_type = "raw"
    await db_session.commit()
    for path in ("/orders", f"/orders/{orders[0].order_id}"):
        response = await client.get(path)
        assert response.status_code == 503
        assert set(response.json()) == {"detail"}


@pytest.mark.anyio
@pytest.mark.parametrize(
    "problem, issue",
    [
        ("missing_payments", "missing_payments"),
        ("missing_items", "missing_items"),
        ("negative_price", "invalid_amounts"),
        ("negative_freight", "invalid_amounts"),
        ("negative_payment", "invalid_amounts"),
        ("one_cent_difference", "amount_mismatch"),
        ("unsupported_payment", "unsupported_payment_type"),
    ],
)
async def test_api_flags_money_problems(order_api, db_session, problem, issue):
    client, _, orders, _ = order_api
    order = orders[0]
    if problem == "missing_payments":
        order.payments.clear()
    elif problem == "missing_items":
        order.items.clear()
    elif problem == "negative_price":
        order.items[0].price_centavos = -1
    elif problem == "negative_freight":
        order.items[0].freight_value_centavos = -1
    elif problem == "negative_payment":
        order.payments[0].payment_value_centavos = -1
    elif problem == "one_cent_difference":
        order.payments[0].payment_value_centavos += 1
    else:
        order.payments[0].payment_type = "unknown"
    await db_session.commit()
    response = await client.get(f"/orders/{order.order_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["data_quality"] == "needs_review"
    assert issue in body["issues"]
    if problem == "missing_payments":
        assert body["money"]["order_total_centavos"] == 33000
        assert body["money"]["paid_total_centavos"] is None
        assert "payments" in body["missing_fields"]
    if problem == "one_cent_difference":
        assert body["money"]["difference_centavos"] == 1


@pytest.mark.anyio
@pytest.mark.parametrize("field", ["dataset_release_id", "scenario_id"])
async def test_order_context_foreign_keys_reject_missing_rows(
    db_session, sample, field
):
    _, orders, _ = sample
    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            await db_session.execute(
                update(Order)
                .where(Order.order_id == orders[0].order_id)
                .values({field: "nonexistent"})
            )
