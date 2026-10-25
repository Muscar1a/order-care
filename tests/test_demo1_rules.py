"""Kiểm thử đầy đủ quy tắc DEMO-1 và các ranh giới nghiệp vụ — M0-11."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import pytest

from order_care.rules.demo1 import Demo1Engine, ActionEligibilityResult
from order_care.core.time_context import (
    SAO_PAULO_TZ,
    is_confirmation_expired,
    is_approval_expired,
)

engine = Demo1Engine()


def test_pol_01_ownership_check():
    """POL-01: Khách không sở hữu đơn bị từ chối truy cập."""
    order = {"order_id": "ord_1", "customer_id": "cust_actual", "order_status": "delivered"}
    res = engine.evaluate_action_eligibility(
        order=order, action_type="cancel", business_time=datetime(2018, 5, 1, tzinfo=SAO_PAULO_TZ),
        requester_customer_id="cust_attacker"
    )
    assert res.status == "access_denied"
    assert res.rule_id == "POL-01"


def test_pol_02_delivered_order_refund_ineligible():
    """POL-02: Đơn đã giao chuẩn không tự động hoàn tiền dù trước đó từng giao trễ."""
    order = {
        "order_id": "ord_1", "customer_id": "c1", "order_status": "delivered",
        "order_delivered_customer_date": "2018-05-15 10:00:00",
        "order_estimated_delivery_date": "2018-05-10 00:00:00",
        "paid_total_centavos": 15000,
    }
    b_time = datetime(2018, 5, 20, 12, 0, 0, tzinfo=SAO_PAULO_TZ)
    res = engine.evaluate_action_eligibility(order, "refund", b_time, requester_customer_id="c1")
    assert res.status == "ineligible"
    assert res.rule_id == "POL-02"


def test_pol_03_and_pol_04_7_day_boundaries():
    """Kiểm tra ranh giới 7 ngày giao trễ (POL-03 vs POL-04)."""
    est = "2018-05-10 00:00:00"
    base_order = {
        "order_id": "ord_late", "customer_id": "c1", "order_status": "shipped",
        "order_delivered_carrier_date": "2018-05-02 10:00:00",
        "order_delivered_customer_date": None,
        "order_estimated_delivery_date": est,
        "paid_total_centavos": 20000,
    }

    # 1. Cùng ngày hẹn (10/5) -> Chưa quá hạn
    day_0 = datetime(2018, 5, 10, 23, 59, 59, tzinfo=SAO_PAULO_TZ)
    r0 = engine.evaluate_action_eligibility(base_order, "refund", day_0, requester_customer_id="c1")
    assert r0.status == "ineligible"
    assert r0.rule_id == "POL-02"

    # 2. Trễ 1 ngày (11/5) -> POL-03 (Chỉ tạo ca giao trễ, chưa đủ điều kiện hoàn)
    day_1 = datetime(2018, 5, 11, 10, 0, 0, tzinfo=SAO_PAULO_TZ)
    r1 = engine.evaluate_action_eligibility(base_order, "refund", day_1, requester_customer_id="c1")
    assert r1.status == "ineligible"
    assert r1.rule_id == "POL-03"

    # 3. Trễ 6 ngày (16/5) -> POL-03 (Vẫn dưới 7 ngày)
    day_6 = datetime(2018, 5, 16, 23, 59, 59, tzinfo=SAO_PAULO_TZ)
    r6 = engine.evaluate_action_eligibility(base_order, "refund", day_6, requester_customer_id="c1")
    assert r6.status == "ineligible"
    assert r6.rule_id == "POL-03"

    # 4. Trễ đúng 7 ngày (17/5) -> POL-04 (Đủ điều kiện gửi đề nghị hoàn toàn đơn, cần duyệt)
    day_7 = datetime(2018, 5, 17, 0, 0, 1, tzinfo=SAO_PAULO_TZ)
    r7 = engine.evaluate_action_eligibility(base_order, "refund", day_7, requester_customer_id="c1")
    assert r7.status == "eligible"
    assert r7.rule_id == "POL-04"
    assert r7.requires_approval is True
    assert r7.amount_centavos == 20000


def test_pol_05_and_pol_06_cancellation_rules():
    """Kiểm tra điều kiện hủy tự phục vụ trước và sau bàn giao bưu cục (POL-05, POL-06)."""
    b_time = datetime(2018, 5, 5, tzinfo=SAO_PAULO_TZ)

    # Đơn đang processing, chưa giao bưu cục -> Đủ điều kiện hủy (POL-05)
    order_proc = {
        "order_id": "ord_proc", "customer_id": "c1", "order_status": "processing",
        "order_delivered_carrier_date": None, "paid_total_centavos": 8500,
    }
    r_proc = engine.evaluate_action_eligibility(order_proc, "cancel", b_time, requester_customer_id="c1")
    assert r_proc.status == "eligible"
    assert r_proc.rule_id == "POL-05"
    assert r_proc.amount_centavos == 8500

    # Đơn đã bàn giao bưu cục (shipped) -> Không được tự hủy (POL-06)
    order_ship = {
        "order_id": "ord_ship", "customer_id": "c1", "order_status": "shipped",
        "order_delivered_carrier_date": "2018-05-03 10:00:00", "paid_total_centavos": 8500,
    }
    r_ship = engine.evaluate_action_eligibility(order_ship, "cancel", b_time, requester_customer_id="c1")
    assert r_ship.status == "ineligible"
    assert r_ship.rule_id == "POL-06"


def test_pol_07_canceled_order_refund():
    """POL-07: Đơn đã hủy có thanh toán đủ điều kiện đề nghị hoàn tiền."""
    order_canceled = {
        "order_id": "ord_canc", "customer_id": "c1", "order_status": "canceled",
        "paid_total_centavos": 12000,
    }
    b_time = datetime(2018, 5, 5, tzinfo=SAO_PAULO_TZ)
    r = engine.evaluate_action_eligibility(order_canceled, "refund", b_time, requester_customer_id="c1")
    assert r.status == "eligible"
    assert r.rule_id == "POL-07"
    assert r.requires_approval is True
    assert r.amount_centavos == 12000


def test_pol_08_disputed_delivery():
    """POL-08: Khách khiếu nại chưa nhận hàng hoặc hàng lỗi -> chuyển xác minh."""
    order = {
        "order_id": "ord_disp", "customer_id": "c1", "order_status": "delivered",
        "order_delivered_customer_date": "2018-05-04 10:00:00", "paid_total_centavos": 5000,
    }
    b_time = datetime(2018, 5, 5, tzinfo=SAO_PAULO_TZ)
    r = engine.evaluate_action_eligibility(
        order, "refund", b_time, requester_customer_id="c1", dispute_type="delivered_not_received"
    )
    assert r.status == "needs_review"
    assert r.rule_id == "POL-08"


def test_pol_09_unreconciled_money():
    """POL-09: Tiền chưa đối chiếu khớp -> chuyển nhân viên xem xét."""
    order = {
        "order_id": "ord_mismatch", "customer_id": "c1", "order_status": "processing",
        "paid_total_centavos": 10000,
    }
    b_time = datetime(2018, 5, 5, tzinfo=SAO_PAULO_TZ)
    r = engine.evaluate_action_eligibility(
        order, "cancel", b_time, requester_customer_id="c1", money_matched=False
    )
    assert r.status == "needs_review"
    assert r.rule_id == "POL-09"


@pytest.mark.parametrize("amount", [None, -1, "10000", True])
def test_pol_09_missing_or_invalid_payment_requires_review(amount):
    order = {"order_id": "o", "customer_id": "c", "order_status": "canceled", "paid_total_centavos": amount}
    result = engine.evaluate_action_eligibility(order, "refund", datetime(2018, 5, 5, tzinfo=SAO_PAULO_TZ), requester_customer_id="c")
    assert result.status == "needs_review"
    assert result.amount_centavos == 0


@pytest.mark.parametrize("field", ["items_count", "payments_count"])
def test_pol_09_missing_related_rows_require_review(field):
    order = {"order_id": "o", "customer_id": "c", "order_status": "processing", "paid_total_centavos": 10000, field: 0}
    result = engine.evaluate_action_eligibility(order, "cancel", datetime(2018, 5, 5, tzinfo=SAO_PAULO_TZ), requester_customer_id="c")
    assert result.status == "needs_review"


def test_pol_10_and_pol_11_conflict_and_already_refunded():
    """POL-10 (chặn cạnh tranh) và POL-11 (chặn hoàn lần hai)."""
    order = {
        "order_id": "ord_multi", "customer_id": "c1", "order_status": "canceled",
        "paid_total_centavos": 15000,
    }
    b_time = datetime(2018, 5, 5, tzinfo=SAO_PAULO_TZ)

    # Đang có active request
    r_conflict = engine.evaluate_action_eligibility(
        order, "refund", b_time, requester_customer_id="c1", has_active_request=True
    )
    assert r_conflict.status == "conflict"
    assert r_conflict.rule_id == "POL-10"

    # Đã hoàn tiền trước đó
    r_done = engine.evaluate_action_eligibility(
        order, "refund", b_time, requester_customer_id="c1", total_refunded_centavos=15000
    )
    assert r_done.status == "ineligible"
    assert r_done.rule_id == "POL-11"
