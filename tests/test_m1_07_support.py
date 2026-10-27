"""Tests for support cases — PRD FR-09, M1-07."""

import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from order_care.db.models import (
    Order,
    OrderItem,
    PaymentComponent,
    Principal,
    Scenario,
    SupportCase,
)
from order_care.support.schemas import SupportCaseCreateInput
from order_care.support.service import SupportCaseService


@pytest.fixture
async def seeded_support_order(db_session):
    suffix = uuid.uuid4().hex

    user = Principal(
        principal_id=f"p_{suffix}",
        username=f"u_{suffix}",
        password_hash="unused",
        role="customer",
        full_name="Support Customer",
        customer_id_mapping=f"c_{suffix}",
    )

    scenario = Scenario(
        scenario_id=f"s_{suffix}",
        scenario_name="Support fixture",
        description="Synthetic support test data",
        source_type="synthetic",
        dataset_release_id="m1-tests-v1",
        generator_version="m1-07-v1",
        generator_seed=1,
        business_time="2018-05-17 12:00:00",
        modified_fields_json="{}",
        expected_flow="support",
    )

    db_session.add_all([user, scenario])
    await db_session.flush()

    # Đơn 1: đang vận chuyển, trễ hạn
    order_shipped = Order(
        order_id=f"o_ship_{suffix}",
        customer_id=user.customer_id_mapping,
        order_status="shipped",
        order_purchase_timestamp="2018-05-01 10:00:00",
        order_approved_at="2018-05-01 10:15:00",
        order_delivered_carrier_date="2018-05-02 10:00:00",
        order_delivered_customer_date=None,
        order_estimated_delivery_date="2018-05-10 00:00:00",
        source_type="synthetic",
        is_scenario_override=True,
        dataset_release_id="m1-tests-v1",
        scenario_id=scenario.scenario_id,
        items=[],
        payments=[],
    )

    # Đơn 2: đã giao
    order_delivered = Order(
        order_id=f"o_deliv_{suffix}",
        customer_id=user.customer_id_mapping,
        order_status="delivered",
        order_purchase_timestamp="2018-05-01 10:00:00",
        order_approved_at="2018-05-01 10:15:00",
        order_delivered_carrier_date="2018-05-02 10:00:00",
        order_delivered_customer_date="2018-05-05 10:00:00",
        order_estimated_delivery_date="2018-05-10 00:00:00",
        source_type="synthetic",
        is_scenario_override=True,
        dataset_release_id="m1-tests-v1",
        scenario_id=scenario.scenario_id,
        items=[],
        payments=[],
    )

    db_session.add_all([order_shipped, order_delivered])
    await db_session.commit()

    return SimpleNamespace(
        user=user,
        order_shipped=order_shipped,
        order_delivered=order_delivered,
        scenario=scenario,
    )


@pytest.mark.anyio
async def test_create_late_delivery_case(db_session, seeded_support_order):
    service = SupportCaseService()

    # Tạo ca cho đơn đang vận chuyển
    case = await service.create_support_case(
        session=db_session,
        principal=seeded_support_order.user,
        order_id=seeded_support_order.order_shipped.order_id,
        payload=SupportCaseCreateInput(
            issue_type="late_delivery",
            notes="Hàng chưa tới nơi",
        ),
    )
    assert case.case_id.startswith("case_")
    assert case.status == "open"
    assert case.issue_type == "late_delivery"

    # Gửi lại trả về đúng ca đó (Idempotency)
    second_call = await service.create_support_case(
        session=db_session,
        principal=seeded_support_order.user,
        order_id=seeded_support_order.order_shipped.order_id,
        payload=SupportCaseCreateInput(
            issue_type="late_delivery",
            notes="Gửi lại lần nữa",
        ),
    )
    assert second_call.case_id == case.case_id


@pytest.mark.anyio
async def test_delivery_status_validation(db_session, seeded_support_order):
    service = SupportCaseService()

    # 1. Báo late_delivery trên đơn đã delivered -> 422
    with pytest.raises(HTTPException) as exc:
        await service.create_support_case(
            session=db_session,
            principal=seeded_support_order.user,
            order_id=seeded_support_order.order_delivered.order_id,
            payload=SupportCaseCreateInput(issue_type="late_delivery"),
        )
    assert exc.value.status_code == 422

    # 2. Báo delivered_not_received trên đơn chưa delivered -> 422
    with pytest.raises(HTTPException) as exc:
        await service.create_support_case(
            session=db_session,
            principal=seeded_support_order.user,
            order_id=seeded_support_order.order_shipped.order_id,
            payload=SupportCaseCreateInput(issue_type="delivered_not_received"),
        )
    assert exc.value.status_code == 422

    # 3. Báo delivered_not_received trên đơn đã delivered -> thành công
    case = await service.create_support_case(
        session=db_session,
        principal=seeded_support_order.user,
        order_id=seeded_support_order.order_delivered.order_id,
        payload=SupportCaseCreateInput(
            issue_type="delivered_not_received",
            notes="Hệ thống báo đã giao nhưng tôi chưa nhận",
        ),
    )
    assert case.status == "open"
    assert case.issue_type == "delivered_not_received"
