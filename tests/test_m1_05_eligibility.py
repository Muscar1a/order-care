import uuid
from contextlib import asynccontextmanager
from datetime import timedelta
from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient
from order_care.eligibility.schemas import EligibilityInput
from order_care.eligibility.service import EligibilityService
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import async_sessionmaker

import order_care.app as api
from order_care.auth.service import AuthService
from order_care.db.models import (
    ActionQuote,
    ActionRequest,
    Order,
    OrderItem,
    PaymentComponent,
    Principal,
    Scenario,
    SimulatedExecution,
    utc_now,
)


@pytest.fixture
async def seeded(db_session):
    suffix = uuid.uuid4().hex

    user = Principal(
        principal_id=f"p_{suffix}",
        username=f"u_{suffix}",
        password_hash="unused",
        role="customer",
        full_name="Customer",
        customer_id_mapping=f"c_{suffix}",
    )

    scenario = Scenario(
        scenario_id=f"s_{suffix}",
        scenario_name="Eligibility fixture",
        description="Synthetic test data",
        source_type="synthetic",
        dataset_release_id="m1-tests-v1",
        generator_version="m1-05-v1",
        generator_seed=1,
        business_time="2018-05-17 12:00:00",
        modified_fields_json="{}",
        expected_flow="eligibility",
    )

    db_session.add_all([user, scenario])
    await db_session.flush()

    order = Order(
        order_id=f"o_{suffix}",
        customer_id=user.customer_id_mapping,
        order_status="shipped",
        order_purchase_timestamp="2018-05-01 10:00:00",
        order_approved_at="2018-05-02 10:00:00",
        order_delivered_carrier_date="2018-05-03 10:00:00",
        order_delivered_customer_date=None,
        order_estimated_delivery_date="2018-05-10 00:00:00",
        source_type="synthetic",
        is_scenario_override=True,
        dataset_release_id="m1-tests-v1",
        scenario_id=scenario.scenario_id,
        items=[
            OrderItem(
                order_item_id=1,
                product_id="product",
                seller_id="seller",
                price_centavos=10000,
                freight_value_centavos=1000,
            ),
        ],
        payments=[
            PaymentComponent(
                payment_sequential=1,
                payment_type="credit_card",
                payment_installments=4,
                payment_value_centavos=11000,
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


async def evaluate(
    session,
    seeded,
    action="refund",
    dispute=None,
):
    return await EligibilityService().check_action_eligibility(
        session,
        seeded.user,
        seeded.order.order_id,
        EligibilityInput(
            action_type=action,
            dispute_type=dispute,
        ),
    )


@pytest.mark.anyio
@pytest.mark.parametrize(
    "day, status, rule",
    [
        (10, "ineligible", "POL-02"),
        (11, "ineligible", "POL-03"),
        (16, "ineligible", "POL-03"),
        (17, "eligible", "POL-04"),
    ],
)
async def test_refund_boundaries(
    db_session,
    seeded,
    day,
    status,
    rule,
):
    seeded.scenario.business_time = f"2018-05-{day} 12:00:00"
    await db_session.flush()

    result = await evaluate(db_session, seeded)

    assert result.status == status
    assert result.rule_id == rule
    assert result.amount_centavos == (11000 if status == "eligible" else 0)
    assert result.requires_approval == (status == "eligible")
    assert result.policy_version == "DEMO-1.0"
    assert result.policy_clause_ids


@pytest.mark.anyio
@pytest.mark.parametrize(
    "status, carrier, expected",
    [
        ("processing", None, "eligible"),
        ("created", None, "eligible"),
        (
            "shipped",
            "2018-05-03 10:00:00",
            "ineligible",
        ),
        (
            "delivered",
            "2018-05-03 10:00:00",
            "ineligible",
        ),
    ],
)
async def test_cancel(
    db_session,
    seeded,
    status,
    carrier,
    expected,
):
    seeded.order.order_status = status
    seeded.order.order_delivered_carrier_date = carrier
    await db_session.flush()

    result = await evaluate(
        db_session,
        seeded,
        "cancel",
    )

    assert result.status == expected


@pytest.mark.anyio
@pytest.mark.parametrize(
    "problem",
    [
        "payment_missing",
        "items_missing",
        "mismatch",
        "unsupported",
        "invalid_context",
        "raw_snapshot",
        "outside_policy",
        "missing_date",
    ],
)
async def test_unsafe_data_needs_review(
    db_session,
    seeded,
    problem,
):
    order = seeded.order

    if problem == "payment_missing":
        order.payments.clear()
    elif problem == "items_missing":
        order.items.clear()
    elif problem == "mismatch":
        order.payments[0].payment_value_centavos += 1
    elif problem == "unsupported":
        order.payments[0].payment_type = "unknown"
    elif problem == "invalid_context":
        order.scenario_id = None
    elif problem == "raw_snapshot":
        order.source_type = "raw"
        order.scenario_id = None
        order.is_scenario_override = False
    elif problem == "outside_policy":
        seeded.scenario.business_time = "2019-01-01 12:00:00"
    else:
        order.order_estimated_delivery_date = ""

    await db_session.flush()

    result = await evaluate(db_session, seeded)

    assert result.status == "needs_review"
    assert result.amount_centavos == 0
    assert result.requires_human_review
    assert not result.requires_approval


@pytest.mark.anyio
@pytest.mark.parametrize(
    "dispute",
    [
        "missing_item",
        "defective_item",
        "delivered_not_received",
    ],
)
async def test_disputes_need_verification(
    db_session,
    seeded,
    dispute,
):
    result = await evaluate(
        db_session,
        seeded,
        dispute=dispute,
    )

    assert result.status == "needs_review"
    assert result.rule_id == "POL-08"


async def add_request(
    session,
    seeded,
    *,
    active=False,
    amount=None,
    outcome="simulated_succeeded",
):
    suffix = uuid.uuid4().hex
    now = utc_now()

    quote = ActionQuote(
        quote_id=f"q_{suffix}",
        order_id=seeded.order.order_id,
        principal_id=seeded.user.principal_id,
        action_type="refund",
        amount_centavos=11000,
        reason="Test",
        policy_clause_id="REF-01",
        policy_version="DEMO-1.0",
        quote_hash="0" * 64,
        confirmation_token=uuid.uuid4().hex,
        expires_at_utc=now + timedelta(minutes=15),
    )

    session.add(quote)
    await session.flush()

    request = ActionRequest(
        request_id=f"r_{suffix}",
        order_id=seeded.order.order_id,
        principal_id=seeded.user.principal_id,
        dataset_release_id="m1-tests-v1",
        scenario_id=seeded.scenario.scenario_id,
        action_type="refund",
        amount_centavos=11000,
        reason="Test",
        policy_clause_id="REF-01",
        policy_version="DEMO-1.0",
        quote_id=quote.quote_id,
        status=("pending_approval" if active else "approved"),
        is_active=active,
        approval_expires_at_utc=now + timedelta(hours=24),
    )

    session.add(request)
    await session.flush()

    if amount is not None:
        session.add(
            SimulatedExecution(
                execution_id=f"e_{suffix}",
                request_id=request.request_id,
                idempotency_key=uuid.uuid4().hex,
                result_status=outcome,
                amount_centavos=amount,
            )
        )
        await session.flush()

    return request


@pytest.mark.anyio
async def test_active_request_blocks_another_proposal(
    db_session,
    seeded,
):
    request = await add_request(
        db_session,
        seeded,
        active=True,
    )

    result = await evaluate(db_session, seeded)

    assert result.status == "ineligible"
    assert result.existing_request_id == request.request_id
    assert result.reason_codes == [
        "ERR_ACTIVE_REQUEST_EXISTS",
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(
    "amount, outcome, status",
    [
        (11000, "simulated_succeeded", "ineligible"),
        (5000, "simulated_succeeded", "needs_review"),
        (-1, "simulated_succeeded", "needs_review"),
        (11001, "simulated_succeeded", "needs_review"),
        (11000, "failed_final", "eligible"),
    ],
)
async def test_execution_history(
    db_session,
    seeded,
    amount,
    outcome,
    status,
):
    await add_request(
        db_session,
        seeded,
        amount=amount,
        outcome=outcome,
    )

    result = await evaluate(db_session, seeded)

    assert result.status == status


@pytest.mark.anyio
async def test_zero_payment_and_missing_clause(
    db_session,
    seeded,
):
    service = EligibilityService()
    service.clauses.pop("REF-01")

    result = await service.check_action_eligibility(
        db_session,
        seeded.user,
        seeded.order.order_id,
        EligibilityInput(action_type="refund"),
    )

    assert result.status == "needs_review"
    assert result.policy_clause_ids == []

    seeded.order.items[0].price_centavos = 0
    seeded.order.items[0].freight_value_centavos = 0
    seeded.order.payments[0].payment_value_centavos = 0
    await db_session.flush()

    result = await evaluate(db_session, seeded)

    assert result.status == "ineligible"
    assert result.reason_codes == [
        "ERR_NO_REFUNDABLE_PAYMENT",
    ]


@pytest.mark.anyio
async def test_check_is_read_only(db_session, seeded):
    result = await evaluate(db_session, seeded)

    assert result.status == "eligible"
    assert not db_session.new
    assert not db_session.dirty
    assert not db_session.deleted


@pytest.mark.anyio
async def test_api(
    test_engine,
    db_session,
    seeded,
    monkeypatch,
):
    factory = async_sessionmaker(
        test_engine,
        expire_on_commit=False,
    )

    @asynccontextmanager
    async def scope():
        async with factory() as session, session.begin():
            yield session

    monkeypatch.setattr(
        api,
        "transaction_scope",
        scope,
    )

    _, token = await AuthService().create_session(
        db_session,
        seeded.user.principal_id,
    )
    await db_session.commit()

    path = f"/orders/{seeded.order.order_id}/eligibility"

    async with AsyncClient(
        transport=ASGITransport(app=api.app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            path,
            params={"action_type": "refund"},
        )
        assert response.status_code == 401

        client.cookies.set(
            "order_care_session",
            token,
        )

        response = await client.get(
            path,
            params={
                "action_type": "refund",
                "amount_centavos": 1,
                "business_time": "2030-01-01T00:00:00Z",
            },
        )

        assert response.status_code == 200
        assert response.json()["amount_centavos"] == 11000
        assert response.json()["status"] == "eligible"

        response = await client.get(
            path,
            params={"action_type": "delete"},
        )
        assert response.status_code == 422

        seeded.user.customer_id_mapping = "other"
        await db_session.commit()

        foreign = await client.get(
            path,
            params={"action_type": "refund"},
        )
        missing = await client.get(
            "/orders/missing/eligibility",
            params={"action_type": "refund"},
        )

        assert foreign.status_code == 404
        assert missing.status_code == 404
        assert foreign.json() == missing.json()


def test_input_rejects_client_context():
    with pytest.raises(ValidationError):
        EligibilityInput.model_validate(
            {
                "action_type": "refund",
                "amount_centavos": 1,
                "business_time": "2030-01-01",
            }
        )
