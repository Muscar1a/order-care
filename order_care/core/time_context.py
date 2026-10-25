"""Quản lý thời gian nghiệp vụ và đồng hồ máy chủ UTC — M0-10.

Yêu cầu PRD §6.4:
1. Mỗi tình huống có business_time cố định (múi giờ America/Sao_Paulo).
2. Ngày hẹn giao xét theo ngày địa phương; cùng ngày hẹn không bị tính là trễ.
3. Không làm lộ mốc tương lai (nếu mốc > business_time thì ẩn/che giấu).
4. Đồng hồ máy chủ UTC dùng cho phiên, xác nhận 15 phút, duyệt 24 giờ và nhật ký.
"""

from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, Optional
from zoneinfo import ZoneInfo

SAO_PAULO_TZ = ZoneInfo("America/Sao_Paulo")


def parse_datetime_flexible(val: Any) -> Optional[datetime]:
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
    except Exception:
        return None


def to_sao_paulo(dt: datetime) -> datetime:
    """Đảm bảo datetime có múi giờ America/Sao_Paulo."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=SAO_PAULO_TZ)
    return dt.astimezone(SAO_PAULO_TZ)


def to_utc(dt: datetime) -> datetime:
    """Đảm bảo datetime có múi giờ UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class TimeContext:
    def __init__(self, business_time: datetime, server_now_utc: Optional[datetime] = None):
        self.business_time = to_sao_paulo(business_time)
        if server_now_utc is None:
            self.server_now_utc = datetime.now(timezone.utc)
        else:
            self.server_now_utc = to_utc(server_now_utc)

    @property
    def business_date(self) -> date:
        return self.business_time.date()


def is_order_late_local(
    estimated_delivery: datetime,
    business_time: datetime,
    delivered_date: Optional[datetime] = None
) -> bool:
    """
    Kiểm tra giao trễ theo ngày địa phương (America/Sao_Paulo).
    Quy tắc:
    - Nếu đã giao trước hoặc tại business_time: so sánh ngày giao với ngày hẹn.
    - Nếu chưa giao tại business_time: so sánh ngày nghiệp vụ với ngày hẹn.
    - Nếu cùng ngày hẹn thì KHÔNG bị coi là trễ.
    """
    est_sp = to_sao_paulo(estimated_delivery)
    b_sp = to_sao_paulo(business_time)

    if delivered_date is not None:
        del_sp = to_sao_paulo(delivered_date)
        # Chỉ xét ngày giao nếu ngày giao đã diễn ra trước hoặc bằng business_time
        if del_sp <= b_sp:
            return del_sp.date() > est_sp.date()

    return b_sp.date() > est_sp.date()


def overdue_days(estimated_delivery: datetime, business_time: datetime) -> int:
    """
    Số ngày trễ theo ngày địa phương.
    Trễ ít nhất 7 ngày: overdue_days >= 7.
    """
    est_sp = to_sao_paulo(estimated_delivery)
    b_sp = to_sao_paulo(business_time)
    diff = (b_sp.date() - est_sp.date()).days
    return max(0, diff)


def mask_future_milestones(order: Dict[str, Any], business_time: datetime) -> Dict[str, Any]:
    """
    Che giấu các mốc thời gian tương lai xảy ra sau business_time.
    Đồng thời điều chỉnh trạng thái nếu trạng thái tương lai là delivered.
    """
    b_sp = to_sao_paulo(business_time)
    masked = dict(order)

    # Danh sách các trường thời gian cần kiểm tra
    time_fields = [
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
    ]

    for field in time_fields:
        raw_val = masked.get(field)
        dt = parse_datetime_flexible(raw_val)
        if dt is not None:
            dt_sp = to_sao_paulo(dt)
            if dt_sp > b_sp:
                masked[field] = None

    # Nếu ngày giao khách ở tương lai, trạng thái không được là delivered
    cust_date = parse_datetime_flexible(order.get("order_delivered_customer_date"))
    if cust_date is not None and to_sao_paulo(cust_date) > b_sp:
        # Nếu đã bàn giao bưu cục trước business_time thì trạng thái là shipped
        carrier_date = parse_datetime_flexible(order.get("order_delivered_carrier_date"))
        if carrier_date is not None and to_sao_paulo(carrier_date) <= b_sp:
            masked["order_status"] = "shipped"
        else:
            masked["order_status"] = "processing"

    return masked


def is_confirmation_expired(
    created_at_utc: datetime,
    server_now_utc: datetime,
    window_minutes: int = 15
) -> bool:
    """Xác nhận khách hết hạn sau 15 phút theo đồng hồ máy chủ UTC."""
    c_utc = to_utc(created_at_utc)
    s_utc = to_utc(server_now_utc)
    return (s_utc - c_utc) > timedelta(minutes=window_minutes)


def is_approval_expired(
    created_at_utc: datetime,
    server_now_utc: datetime,
    window_hours: int = 24
) -> bool:
    """Đề nghị chờ duyệt hết hạn sau 24 giờ theo đồng hồ máy chủ UTC."""
    c_utc = to_utc(created_at_utc)
    s_utc = to_utc(server_now_utc)
    return (s_utc - c_utc) > timedelta(hours=window_hours)
