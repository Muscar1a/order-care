"""Quản lý thời gian nghiệp vụ và đồng hồ máy chủ UTC — Chuẩn Production & M0-10.

1. Sử dụng đồng hồ thực UTC (now_utc) cho toàn bộ phiên giao dịch thời gian thực.
2. Hỗ trợ tính toán giao trễ theo ngày địa phương hoặc UTC.
3. Tương thích ngược với các trường hợp kiểm thử có business_time.
"""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

SAO_PAULO_TZ = ZoneInfo("America/Sao_Paulo")


def now_utc() -> datetime:
    """Trả về thời gian hiện tại của hệ thống theo chuẩn UTC."""
    return datetime.now(UTC)


def parse_datetime_flexible(val: Any) -> datetime | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val
    text = str(val).strip()
    if not text:
        return None
    try:
        # Hỗ trợ YYYY-MM-DD HH:MM:SS hoặc ISO
        if "T" in text:
            return datetime.fromisoformat(text)
        return datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return None


def to_sao_paulo(dt: datetime) -> datetime:
    """Đảm bảo datetime có múi giờ America/Sao_Paulo."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=SAO_PAULO_TZ)
    return dt.astimezone(SAO_PAULO_TZ)


def to_utc(dt: datetime) -> datetime:
    """Đảm bảo datetime có múi giờ UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class TimeContext:
    def __init__(
        self,
        business_time: datetime | None = None,
        server_now_utc: datetime | None = None,
    ):
        if business_time is None:
            self.business_time = to_sao_paulo(now_utc())
        else:
            self.business_time = to_sao_paulo(business_time)

        if server_now_utc is None:
            self.server_now_utc = now_utc()
        else:
            self.server_now_utc = to_utc(server_now_utc)

    @property
    def business_date(self) -> date:
        return self.business_time.date()


def is_order_late_local(
    estimated_delivery: datetime,
    business_time: datetime | None = None,
    delivered_date: datetime | None = None,
) -> bool:
    """
    Kiểm tra giao trễ theo ngày địa phương.
    Nếu business_time là None, dùng now_utc().
    """
    if business_time is None:
        business_time = now_utc()
    est_sp = to_sao_paulo(estimated_delivery)
    b_sp = to_sao_paulo(business_time)

    if delivered_date is not None:
        del_sp = to_sao_paulo(delivered_date)
        if del_sp <= b_sp:
            return del_sp.date() > est_sp.date()

    return b_sp.date() > est_sp.date()


def overdue_days(
    estimated_delivery: datetime, business_time: datetime | None = None
) -> int:
    """
    Số ngày trễ theo ngày địa phương.
    Nếu business_time là None, dùng now_utc().
    """
    if business_time is None:
        business_time = now_utc()
    est_sp = to_sao_paulo(estimated_delivery)
    b_sp = to_sao_paulo(business_time)
    diff = (b_sp.date() - est_sp.date()).days
    return max(0, diff)


def mask_future_milestones(
    order: dict[str, Any], business_time: datetime | None = None
) -> dict[str, Any]:
    """
    Che giấu các mốc thời gian tương lai xảy ra sau business_time nếu có chỉ định.
    Nếu business_time là None, không che giấu mốc nào vì là dữ liệu thực tế.
    """
    if business_time is None:
        return dict(order)

    b_sp = to_sao_paulo(business_time)
    masked = dict(order)

    time_fields = [
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
    ]

    for field in time_fields:
        val_str = masked.get(field)
        if val_str:
            dt = parse_datetime_flexible(val_str)
            if dt and to_sao_paulo(dt) > b_sp:
                masked[field] = None

    if (
        masked.get("order_delivered_customer_date") is None
        and masked.get("order_status") == "delivered"
    ):
        if masked.get("order_delivered_carrier_date") is not None:
            masked["order_status"] = "shipped"
        else:
            masked["order_status"] = "processing"

    return masked


def is_confirmation_expired(
    created_at_utc: datetime, server_now_utc: datetime, window_minutes: int = 15
) -> bool:
    """Xác nhận khách hết hạn sau 15 phút theo đồng hồ máy chủ UTC."""
    c_utc = to_utc(created_at_utc)
    s_utc = to_utc(server_now_utc)
    return (s_utc - c_utc) > timedelta(minutes=window_minutes)


def is_approval_expired(
    created_at_utc: datetime, server_now_utc: datetime, window_hours: int = 24
) -> bool:
    """Đề nghị chờ duyệt hết hạn sau 24 giờ theo đồng hồ máy chủ UTC."""
    c_utc = to_utc(created_at_utc)
    s_utc = to_utc(server_now_utc)
    return (s_utc - c_utc) > timedelta(hours=window_hours)
