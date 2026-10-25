"""Kiểm thử tách ngày nghiệp vụ khỏi đồng hồ máy chủ UTC — M0-10."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import pytest

from order_care.core.time_context import (
    SAO_PAULO_TZ,
    to_sao_paulo,
    to_utc,
    is_order_late_local,
    overdue_days,
    mask_future_milestones,
    is_confirmation_expired,
    is_approval_expired,
)


def test_local_calendar_day_delivery_boundary():
    """Ngày hẹn xét theo ngày địa phương; cùng ngày hẹn không bị tính là trễ."""
    est = datetime(2018, 5, 10, 0, 0, 0, tzinfo=SAO_PAULO_TZ)

    # Cùng ngày hẹn lúc 23:59:59 -> Không trễ
    same_day_evening = datetime(2018, 5, 10, 23, 59, 59, tzinfo=SAO_PAULO_TZ)
    assert not is_order_late_local(est, same_day_evening)
    assert overdue_days(est, same_day_evening) == 0

    # Sang ngày hôm sau (00:00:01) -> Bắt đầu trễ 1 ngày
    next_day_morning = datetime(2018, 5, 11, 0, 0, 1, tzinfo=SAO_PAULO_TZ)
    assert is_order_late_local(est, next_day_morning)
    assert overdue_days(est, next_day_morning) == 1

    # Trễ 6 ngày (est + 6 ngày: 16/5) -> Trễ nhưng chưa đủ 7 ngày cho hoàn tiền
    day_6_late = datetime(2018, 5, 16, 12, 0, 0, tzinfo=SAO_PAULO_TZ)
    assert is_order_late_local(est, day_6_late)
    assert overdue_days(est, day_6_late) == 6

    # Trễ 7 ngày (est + 7 ngày: 17/5) -> Đủ điều kiện 7 ngày theo POL-04
    day_7_late = datetime(2018, 5, 17, 12, 0, 0, tzinfo=SAO_PAULO_TZ)
    assert is_order_late_local(est, day_7_late)
    assert overdue_days(est, day_7_late) == 7


def test_mask_future_milestones():
    """Tình huống chưa giao tại ngày X không được lộ mốc giao tương lai."""
    business_time = datetime(2018, 5, 12, 12, 0, 0, tzinfo=SAO_PAULO_TZ)

    order = {
        "order_id": "test_ord_1",
        "order_status": "delivered",
        "order_purchase_timestamp": "2018-05-01 10:00:00",
        "order_approved_at": "2018-05-01 10:30:00",
        "order_delivered_carrier_date": "2018-05-05 14:00:00",
        "order_delivered_customer_date": "2018-05-15 16:00:00",  # Tương lai so với 12/05
        "order_estimated_delivery_date": "2018-05-10 00:00:00",
    }

    masked = mask_future_milestones(order, business_time)

    # Mốc giao khách hàng ở tương lai phải bị ẩn (None)
    assert masked["order_delivered_customer_date"] is None
    # Trạng thái không thể là 'delivered' mà phải là 'shipped' (do đã giao bưu cục ngày 05/05)
    assert masked["order_status"] == "shipped"
    # Mốc bưu cục ở quá khứ vẫn được giữ
    assert masked["order_delivered_carrier_date"] == "2018-05-05 14:00:00"


def test_utc_server_clock_operational_timeouts():
    """Hạn xác nhận 15 phút và duyệt 24 giờ dùng đồng hồ máy chủ UTC."""
    now_utc = datetime(2026, 10, 25, 12, 0, 0, tzinfo=timezone.utc)

    # 1. Xác nhận 15 phút (900 giây)
    t_14m59s_ago = now_utc - timedelta(minutes=14, seconds=59)
    assert not is_confirmation_expired(t_14m59s_ago, now_utc)

    t_15m01s_ago = now_utc - timedelta(minutes=15, seconds=1)
    assert is_confirmation_expired(t_15m01s_ago, now_utc)

    # 2. Duyệt 24 giờ
    t_23h59m_ago = now_utc - timedelta(hours=23, minutes=59)
    assert not is_approval_expired(t_23h59m_ago, now_utc)

    t_24h01m_ago = now_utc - timedelta(hours=24, minutes=1)
    assert is_approval_expired(t_24h01m_ago, now_utc)
