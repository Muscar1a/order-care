"""Kiểm thử đơn vị cho Động cơ Chính sách Amazon (AMAZON-1.0) — PRD & Technical Design."""

from datetime import datetime, timedelta, timezone
import pytest

from order_care.rules.amazon import AmazonPolicyEngine


@pytest.fixture
def policy_engine():
    return AmazonPolicyEngine()


def test_amazon_cancel_pre_shipment_eligible(policy_engine):
    """AMZ-ORD-CANCEL-PRE: Đơn chưa xuất kho được hủy tự phục vụ, hoàn tiền 100%, không cần duyệt."""
    now = datetime(2026, 11, 4, 12, 0, 0, tzinfo=timezone.utc)
    order = {
        "order_id": "ord_test_001",
        "customer_id": "cust_123",
        "order_status": "processing",
        "order_purchase_timestamp": "2026-11-04 10:00:00",
        "order_estimated_delivery_date": "2026-11-18 23:59:59",
        "order_delivered_carrier_date": None,
        "order_delivered_customer_date": None,
        "paid_total_centavos": 15000,
        "items_count": 2,
        "payments_count": 1,
        "money_matched": True,
    }

    result = policy_engine.evaluate_action_eligibility(
        order=order,
        action_type="cancel",
        current_time=now,
        requester_customer_id="cust_123",
    )

    assert result.status == "eligible"
    assert result.policy_clause_id == "AMZ-ORD-CANCEL-PRE"
    assert result.rule_id == "POL-AMZ-ORD-01"
    assert result.amount_centavos == 15000
    assert result.requires_approval is False  # Tự động thực thi
    assert result.reason_code == "OK_CANCEL_ELIGIBLE"


def test_amazon_cancel_post_shipment_locked(policy_engine):
    """AMZ-ORD-CANCEL-POST: Đơn đã giao bưu cục bị khóa tính năng hủy."""
    now = datetime(2026, 11, 4, 12, 0, 0, tzinfo=timezone.utc)
    order = {
        "order_id": "ord_test_002",
        "customer_id": "cust_123",
        "order_status": "shipped",
        "order_purchase_timestamp": "2026-11-01 10:00:00",
        "order_delivered_carrier_date": "2026-11-03 14:00:00",
        "order_delivered_customer_date": None,
        "order_estimated_delivery_date": "2026-11-15 23:59:59",
        "paid_total_centavos": 20000,
        "items_count": 1,
        "payments_count": 1,
        "money_matched": True,
    }

    result = policy_engine.evaluate_action_eligibility(
        order=order,
        action_type="cancel",
        current_time=now,
        requester_customer_id="cust_123",
    )

    assert result.status == "ineligible"
    assert result.policy_clause_id == "AMZ-ORD-CANCEL-POST"
    assert result.reason_code == "ERR_CANNOT_CANCEL_HANDED_TO_CARRIER"


def test_amazon_ship_late_48h_buffer(policy_engine):
    """AMZ-SHIP-LATE-48H: Đơn trễ hạn dự kiến dưới 48 giờ yêu cầu chờ thêm."""
    est = datetime(2026, 11, 4, 10, 0, 0, tzinfo=timezone.utc)
    now = est + timedelta(hours=24)  # Trễ 24 giờ (< 48 giờ)

    order = {
        "order_id": "ord_test_003",
        "customer_id": "cust_123",
        "order_status": "shipped",
        "order_purchase_timestamp": "2026-10-25 10:00:00",
        "order_delivered_carrier_date": "2026-10-26 14:00:00",
        "order_delivered_customer_date": None,
        "order_estimated_delivery_date": est.strftime("%Y-%m-%d %H:%M:%S"),
        "paid_total_centavos": 35000,
        "items_count": 1,
        "payments_count": 1,
        "money_matched": True,
    }

    result = policy_engine.evaluate_action_eligibility(
        order=order,
        action_type="refund",
        current_time=now,
        requester_customer_id="cust_123",
    )

    assert result.status == "ineligible"
    assert result.policy_clause_id == "AMZ-SHIP-LATE-48H"
    assert result.reason_code == "ERR_SHIP_WAIT_48H"


def test_amazon_ship_late_over_48h_eligible(policy_engine):
    """AMZ-SHIP-LATE-30D: Đơn trễ hạn quá 48 giờ được gửi đề nghị hoàn tiền tới người duyệt."""
    est = datetime(2026, 11, 1, 10, 0, 0, tzinfo=timezone.utc)
    now = est + timedelta(hours=72)  # Trễ 72 giờ (> 48 giờ)

    order = {
        "order_id": "ord_test_004",
        "customer_id": "cust_123",
        "order_status": "shipped",
        "order_purchase_timestamp": "2026-10-20 10:00:00",
        "order_delivered_carrier_date": "2026-10-22 14:00:00",
        "order_delivered_customer_date": None,
        "order_estimated_delivery_date": est.strftime("%Y-%m-%d %H:%M:%S"),
        "paid_total_centavos": 42000,
        "items_count": 2,
        "payments_count": 1,
        "money_matched": True,
    }

    result = policy_engine.evaluate_action_eligibility(
        order=order,
        action_type="refund",
        current_time=now,
        requester_customer_id="cust_123",
    )

    assert result.status == "eligible"
    assert result.policy_clause_id == "AMZ-SHIP-LATE-30D"
    assert result.amount_centavos == 42000
    assert result.requires_approval is True  # Cần người duyệt kiểm tra vận đơn


def test_amazon_return_std_30d_within_window(policy_engine):
    """AMZ-RET-STD-30D: Đơn đã giao trong vòng 30 ngày đủ điều kiện đổi trả gửi duyệt."""
    deliv = datetime(2026, 10, 20, 10, 0, 0, tzinfo=timezone.utc)
    now = datetime(2026, 11, 4, 10, 0, 0, tzinfo=timezone.utc)  # 15 ngày sau khi nhận

    order = {
        "order_id": "ord_test_005",
        "customer_id": "cust_123",
        "order_status": "delivered",
        "order_purchase_timestamp": "2026-10-15 10:00:00",
        "order_delivered_carrier_date": "2026-10-17 14:00:00",
        "order_delivered_customer_date": deliv.strftime("%Y-%m-%d %H:%M:%S"),
        "order_estimated_delivery_date": "2026-10-25 23:59:59",
        "paid_total_centavos": 89000,
        "items_count": 1,
        "payments_count": 1,
        "money_matched": True,
    }

    result = policy_engine.evaluate_action_eligibility(
        order=order,
        action_type="refund",
        current_time=now,
        requester_customer_id="cust_123",
    )

    assert result.status == "eligible"
    assert result.policy_clause_id == "AMZ-RET-STD-30D"
    assert result.requires_approval is True  # Cần người duyệt kiểm tra kiện hàng trả


def test_amazon_return_std_30d_expired(policy_engine):
    """AMZ-RET-STD-30D: Đơn đã giao quá 30 ngày bị từ chối đổi trả."""
    deliv = datetime(2026, 9, 1, 10, 0, 0, tzinfo=timezone.utc)
    now = datetime(2026, 11, 4, 10, 0, 0, tzinfo=timezone.utc)  # > 60 ngày

    order = {
        "order_id": "ord_test_006",
        "customer_id": "cust_123",
        "order_status": "delivered",
        "order_purchase_timestamp": "2026-08-25 10:00:00",
        "order_delivered_carrier_date": "2026-08-28 14:00:00",
        "order_delivered_customer_date": deliv.strftime("%Y-%m-%d %H:%M:%S"),
        "order_estimated_delivery_date": "2026-09-05 23:59:59",
        "paid_total_centavos": 89000,
        "items_count": 1,
        "payments_count": 1,
        "money_matched": True,
    }

    result = policy_engine.evaluate_action_eligibility(
        order=order,
        action_type="refund",
        current_time=now,
        requester_customer_id="cust_123",
    )

    assert result.status == "ineligible"
    assert result.reason_code == "ERR_RETURN_PERIOD_EXPIRED"
