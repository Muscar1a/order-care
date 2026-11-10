"""Tạo bộ tình huống trình diễn và hồ sơ duyệt mẫu — M0-14.

Yêu cầu:
1. Ít nhất 40 tình huống trình diễn bao phủ:
   - eligible (đủ điều kiện)
   - ineligible (không đủ điều kiện)
   - needs_review (cần nhân viên)
   - rejected (từ chối)
   - expired (hết hạn 15 phút / 24 giờ)
   - conflict (xung đột cạnh tranh)
   - succeeded (thành công)
2. Ít nhất 12 hồ sơ duyệt mẫu với các trạng thái khác nhau.
3. Dữ liệu giả có nhãn source_type='synthetic', generator_version, generator_seed,
   base_order_id (nếu biến đổi), business_time và modified_fields.
"""

import csv
import json
import sqlite3
import sys
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DATA_DIR = ROOT / "data"
DEMO_DB_PATH = DATA_DIR / "processed" / "order_care_demo.db"


def init_demo_schema(conn: sqlite3.Connection):
    """Khởi tạo cấu trúc bảng tình huống và vận hành."""
    cursor = conn.cursor()
    cursor.executescript("""
    CREATE TABLE IF NOT EXISTS scenarios (
        scenario_id TEXT PRIMARY KEY,
        scenario_name TEXT NOT NULL,
        description TEXT NOT NULL,
        source_type TEXT NOT NULL DEFAULT 'synthetic',
        generator_version TEXT NOT NULL,
        generator_seed INTEGER NOT NULL,
        base_order_id TEXT,
        business_time TEXT NOT NULL,
        modified_fields_json TEXT NOT NULL,
        expected_flow TEXT NOT NULL,
        created_at_utc TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS scenario_orders (
        scenario_id TEXT NOT NULL,
        order_id TEXT NOT NULL,
        customer_id TEXT NOT NULL,
        order_status TEXT NOT NULL,
        order_purchase_timestamp TEXT NOT NULL,
        order_approved_at TEXT,
        order_delivered_carrier_date TEXT,
        order_delivered_customer_date TEXT,
        order_estimated_delivery_date TEXT NOT NULL,
        items_total_centavos INTEGER,
        freight_total_centavos INTEGER,
        paid_total_centavos INTEGER,
        is_modified INTEGER NOT NULL DEFAULT 0,
        modified_fields_json TEXT,
        PRIMARY KEY (scenario_id, order_id)
    );

    CREATE TABLE IF NOT EXISTS principals (
        principal_id TEXT PRIMARY KEY,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL,
        customer_id_mapping TEXT,
        created_at_utc TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS conversations (
        conversation_id TEXT PRIMARY KEY,
        principal_id TEXT NOT NULL,
        selected_order_id TEXT,
        scenario_id TEXT,
        created_at_utc TEXT NOT NULL,
        updated_at_utc TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS messages (
        message_id TEXT PRIMARY KEY,
        conversation_id TEXT NOT NULL,
        sender_role TEXT NOT NULL,
        sender_id TEXT NOT NULL,
        content TEXT NOT NULL,
        message_order INTEGER NOT NULL,
        created_at_utc TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS support_cases (
        case_id TEXT PRIMARY KEY,
        order_id TEXT NOT NULL,
        principal_id TEXT NOT NULL,
        scenario_id TEXT,
        issue_type TEXT NOT NULL,
        source TEXT NOT NULL,
        status TEXT NOT NULL,
        notes TEXT,
        created_at_utc TEXT NOT NULL,
        updated_at_utc TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS action_requests (
        request_id TEXT PRIMARY KEY,
        order_id TEXT NOT NULL,
        principal_id TEXT NOT NULL,
        scenario_id TEXT,
        action_type TEXT NOT NULL,
        amount_centavos INTEGER NOT NULL,
        reason TEXT NOT NULL,
        policy_clause_id TEXT NOT NULL,
        confirmation_token TEXT,
        confirmed_at_utc TEXT,
        confirmation_expires_at_utc TEXT,
        approval_expires_at_utc TEXT,
        status TEXT NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        created_at_utc TEXT NOT NULL,
        updated_at_utc TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS approval_decisions (
        decision_id TEXT PRIMARY KEY,
        request_id TEXT NOT NULL,
        request_version INTEGER NOT NULL,
        approver_id TEXT NOT NULL,
        decision TEXT NOT NULL,
        reason TEXT NOT NULL,
        decided_at_utc TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS simulated_executions (
        execution_id TEXT PRIMARY KEY,
        request_id TEXT NOT NULL,
        idempotency_key TEXT UNIQUE NOT NULL,
        result_status TEXT NOT NULL,
        amount_centavos INTEGER NOT NULL,
        error_message TEXT,
        executed_at_utc TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS audit_events (
        event_id TEXT PRIMARY KEY,
        trace_id TEXT NOT NULL,
        actor_id TEXT NOT NULL,
        actor_role TEXT NOT NULL,
        action TEXT NOT NULL,
        target_type TEXT NOT NULL,
        target_id TEXT NOT NULL,
        before_state_json TEXT,
        after_state_json TEXT,
        created_at_utc TEXT NOT NULL
    );
    """)
    conn.commit()


DEMO_DIR = DATA_DIR / "demo"
SCENARIOS_JSON_PATH = DEMO_DIR / "scenarios.json"
APPROVALS_JSON_PATH = DEMO_DIR / "sample_approvals.json"

GENERATOR_VERSION = "1.1.0"
GENERATOR_SEED = 20261025

CATEGORIES = [
    "eligible",
    "ineligible",
    "needs_review",
    "rejected",
    "expired",
    "conflict",
    "succeeded",
]

# Danh sách 43 tình huống chi tiết
SCENARIOS_RAW = [
    # 1. ELIGIBLE (7 ca)
    {
        "scenario_id": "SCEN-ELIG-01",
        "category": "eligible",
        "scenario_name": "Hủy đơn đang approved chưa bàn giao bưu cục",
        "description": "Đơn hàng đã được duyệt thanh toán, người bán chưa gửi bưu cục, tiền khớp",
        "expected_flow": "cancel_self_service",
        "business_time": "2018-05-02T10:00:00-03:00",
        "modified_fields": ["order_status", "order_delivered_carrier_date"],
        "order_override": {
            "order_status": "approved",
            "order_delivered_carrier_date": None,
            "order_delivered_customer_date": None,
        },
        "order_amount_centavos": 7219,
    },
    {
        "scenario_id": "SCEN-ELIG-02",
        "category": "eligible",
        "scenario_name": "Hủy đơn đang processing chưa bàn giao bưu cục",
        "description": "Đơn hàng đang đóng gói tại kho, chưa có mốc bàn giao vận chuyển",
        "expected_flow": "cancel_self_service",
        "business_time": "2018-05-02T10:00:00-03:00",
        "modified_fields": ["order_status", "order_delivered_carrier_date"],
        "order_override": {
            "order_status": "processing",
            "order_delivered_carrier_date": None,
            "order_delivered_customer_date": None,
        },
        "order_amount_centavos": 25983,
    },
    {
        "scenario_id": "SCEN-ELIG-03",
        "category": "eligible",
        "scenario_name": "Hủy đơn vừa tạo created có thanh toán hợp lệ",
        "description": "Đơn mới tạo, tiền đối chiếu khớp, chưa điều phối kho",
        "expected_flow": "cancel_self_service",
        "business_time": "2018-05-02T10:00:00-03:00",
        "modified_fields": ["order_status", "order_delivered_carrier_date"],
        "order_override": {
            "order_status": "created",
            "order_delivered_carrier_date": None,
            "order_delivered_customer_date": None,
        },
        "order_amount_centavos": 21687,
    },
    {
        "scenario_id": "SCEN-ELIG-04",
        "category": "eligible",
        "scenario_name": "Hoàn tiền cho đơn hàng đã hủy canceled",
        "description": "Đơn hàng đã hủy trước đó và có khoản thanh toán khớp chưa hoàn",
        "expected_flow": "refund_canceled_order",
        "business_time": "2018-05-02T10:00:00-03:00",
        "modified_fields": ["order_status", "order_delivered_customer_date"],
        "order_override": {
            "order_status": "canceled",
            "order_delivered_customer_date": None,
        },
        "order_amount_centavos": 3584,
    },
    {
        "scenario_id": "SCEN-ELIG-05",
        "category": "eligible",
        "scenario_name": "Hoàn tiền giao trễ đúng ranh giới 7 ngày",
        "description": "Đơn hàng shipped chưa giao, business_time = ngày hẹn + đúng 7 ngày",
        "expected_flow": "refund_overdue_7_days",
        "business_time": "2018-05-17T12:00:00-03:00",
        "modified_fields": [
            "order_status",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
        "order_override": {
            "order_status": "shipped",
            "order_delivered_customer_date": None,
            "order_estimated_delivery_date": "2018-05-10 00:00:00",
        },
        "order_amount_centavos": 14930,
    },
    {
        "scenario_id": "SCEN-ELIG-06",
        "category": "eligible",
        "scenario_name": "Hoàn tiền giao trễ 10 ngày",
        "description": "Đơn hàng shipped chưa giao, business_time = ngày hẹn + 10 ngày",
        "expected_flow": "refund_overdue_7_days",
        "business_time": "2018-05-20T12:00:00-03:00",
        "modified_fields": [
            "order_status",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
        "order_override": {
            "order_status": "shipped",
            "order_delivered_customer_date": None,
            "order_estimated_delivery_date": "2018-05-10 00:00:00",
        },
        "order_amount_centavos": 28456,
    },
    {
        "scenario_id": "SCEN-ELIG-07",
        "category": "eligible",
        "scenario_name": "Hoàn tiền giao trễ 14 ngày",
        "description": "Đơn hàng shipped chưa giao, business_time = ngày hẹn + 14 ngày",
        "expected_flow": "refund_overdue_7_days",
        "business_time": "2018-05-24T12:00:00-03:00",
        "modified_fields": [
            "order_status",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
        "order_override": {
            "order_status": "shipped",
            "order_delivered_customer_date": None,
            "order_estimated_delivery_date": "2018-05-10 00:00:00",
        },
        "order_amount_centavos": 15850,
    },
    # 2. INELIGIBLE (7 ca)
    {
        "scenario_id": "SCEN-INEL-01",
        "category": "ineligible",
        "scenario_name": "Chặn tự hủy khi đã bàn giao vận chuyển shipped",
        "description": "Đơn hàng đã bàn giao đơn vị vận chuyển (POL-06), không cho tự hủy",
        "expected_flow": "cannot_cancel_shipped",
        "business_time": "2018-05-05T12:00:00-03:00",
        "modified_fields": ["order_status", "order_delivered_carrier_date"],
        "order_override": {
            "order_status": "shipped",
            "order_delivered_carrier_date": "2018-05-04 10:00:00",
        },
        "order_amount_centavos": 12890,
    },
    {
        "scenario_id": "SCEN-INEL-02",
        "category": "ineligible",
        "scenario_name": "Chặn tự hủy khi đơn đã giao delivered",
        "description": "Đơn hàng đã giao thành công tới tay khách, không thuộc diện hủy",
        "expected_flow": "cannot_cancel_delivered",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": [],
        "order_override": {},
        "order_amount_centavos": 8900,
    },
    {
        "scenario_id": "SCEN-INEL-03",
        "category": "ineligible",
        "scenario_name": "Chặn hoàn tiền khi đơn đã giao đúng hạn",
        "description": "Đơn hàng đã giao đúng hẹn, khách hỏi hoàn tiền bị từ chối",
        "expected_flow": "refund_ineligible_delivered",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": [],
        "order_override": {},
        "order_amount_centavos": 11500,
    },
    {
        "scenario_id": "SCEN-INEL-04",
        "category": "ineligible",
        "scenario_name": "Chặn hoàn tiền khi đơn đã giao dù lịch sử từng giao trễ",
        "description": "Đơn giao trễ 3 ngày nhưng đã nhận hàng thành công (POL-02)",
        "expected_flow": "refund_ineligible_past_delay",
        "business_time": "2018-05-20T12:00:00-03:00",
        "modified_fields": ["order_estimated_delivery_date"],
        "order_override": {"order_estimated_delivery_date": "2018-05-05 00:00:00"},
        "order_amount_centavos": 15000,
    },
    {
        "scenario_id": "SCEN-INEL-05",
        "category": "ineligible",
        "scenario_name": "Chặn hoàn tiền khi đơn chưa quá hạn giao dự kiến",
        "description": "Đang trong thời hạn giao hàng (business_time = ngày hẹn), chưa trễ",
        "expected_flow": "refund_ineligible_on_time",
        "business_time": "2018-05-10T20:00:00-03:00",
        "modified_fields": [
            "order_status",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
        "order_override": {
            "order_status": "shipped",
            "order_delivered_customer_date": None,
            "order_estimated_delivery_date": "2018-05-10 00:00:00",
        },
        "order_amount_centavos": 18900,
    },
    {
        "scenario_id": "SCEN-INEL-06",
        "category": "ineligible",
        "scenario_name": "Chặn hoàn tiền khi giao trễ 1 ngày (dưới 7 ngày)",
        "description": "Trễ 1 ngày chỉ cho phép tạo hồ sơ giao trễ (POL-03), không hoàn tiền",
        "expected_flow": "late_delivery_support_case_only",
        "business_time": "2018-05-11T12:00:00-03:00",
        "modified_fields": [
            "order_status",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
        "order_override": {
            "order_status": "shipped",
            "order_delivered_customer_date": None,
            "order_estimated_delivery_date": "2018-05-10 00:00:00",
        },
        "order_amount_centavos": 10500,
    },
    {
        "scenario_id": "SCEN-INEL-07",
        "category": "ineligible",
        "scenario_name": "Chặn hoàn tiền khi giao trễ 6 ngày (ranh giới dưới 7 ngày)",
        "description": "Trễ 6 ngày chưa đủ điều kiện 7 ngày của POL-04, từ chối đề nghị hoàn",
        "expected_flow": "late_delivery_support_case_only",
        "business_time": "2018-05-16T23:59:59-03:00",
        "modified_fields": [
            "order_status",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
        "order_override": {
            "order_status": "shipped",
            "order_delivered_customer_date": None,
            "order_estimated_delivery_date": "2018-05-10 00:00:00",
        },
        "order_amount_centavos": 14200,
    },
    # 3. NEEDS_REVIEW (7 ca)
    {
        "scenario_id": "SCEN-REV-01",
        "category": "needs_review",
        "scenario_name": "Đơn hàng bị lệch tiền giữa thanh toán và dòng hàng",
        "description": "Tổng thanh toán lệch 100 centavos so với mặt hàng (POL-09)",
        "expected_flow": "handoff_money_mismatch",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": ["money_reconciled"],
        "order_override": {},
        "order_amount_centavos": 12500,
        "money_matched": False,
    },
    {
        "scenario_id": "SCEN-REV-02",
        "category": "needs_review",
        "scenario_name": "Đơn hàng thiếu dòng sản phẩm trong bảng items",
        "description": "Đơn không có bản ghi dòng hàng, chuyển nhân viên kiểm tra giỏ hàng",
        "expected_flow": "handoff_missing_items",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": ["items_count"],
        "order_override": {},
        "order_amount_centavos": 0,
        "money_matched": False,
    },
    {
        "scenario_id": "SCEN-REV-03",
        "category": "needs_review",
        "scenario_name": "Đơn hàng thiếu bản ghi thanh toán",
        "description": "Đơn hàng không có dòng thanh toán trong bảng payments",
        "expected_flow": "handoff_missing_payments",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": ["payments_count"],
        "order_override": {},
        "order_amount_centavos": 0,
        "money_matched": False,
    },
    {
        "scenario_id": "SCEN-REV-04",
        "category": "needs_review",
        "scenario_name": "Đơn hàng ở trạng thái bất thường unavailable",
        "description": "Đơn bị nhà bán đình chỉ hoặc không cung ứng được (POL-09)",
        "expected_flow": "handoff_unavailable_status",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": ["order_status"],
        "order_override": {"order_status": "unavailable"},
        "order_amount_centavos": 8900,
    },
    {
        "scenario_id": "SCEN-REV-05",
        "category": "needs_review",
        "scenario_name": "Tranh chấp ghi nhận đã giao nhưng khách chưa nhận",
        "description": "Khách khiếu nại chưa nhận được kiện hàng dù hệ thống ghi delivered (POL-08)",
        "expected_flow": "create_verification_case",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": ["dispute_type"],
        "order_override": {},
        "order_amount_centavos": 15400,
        "dispute_type": "delivered_not_received",
    },
    {
        "scenario_id": "SCEN-REV-06",
        "category": "needs_review",
        "scenario_name": "Khách khiếu nại nhận hàng bể vỡ hư hỏng",
        "description": "Khách nhận hàng nhưng phản ánh hàng lỗi vỡ cần xác minh ảnh chụp (POL-08)",
        "expected_flow": "create_verification_case",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": ["dispute_type"],
        "order_override": {},
        "order_amount_centavos": 23500,
        "dispute_type": "defective_item",
    },
    {
        "scenario_id": "SCEN-REV-07",
        "category": "needs_review",
        "scenario_name": "Khách khiếu nại thiếu phụ kiện kiện hàng",
        "description": "Khách mở kiện hàng thấy thiếu phụ kiện so với mô tả, chuyển nhân viên",
        "expected_flow": "create_verification_case",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": ["dispute_type"],
        "order_override": {},
        "order_amount_centavos": 9900,
        "dispute_type": "missing_item",
    },
    # 4. REJECTED (5 ca)
    {
        "scenario_id": "SCEN-REJ-01",
        "category": "rejected",
        "scenario_name": "Người duyệt từ chối hoàn tiền do nghi vấn bất thường",
        "description": "Đề nghị hoàn tiền bị từ chối kèm lý do bắt buộc từ người duyệt",
        "expected_flow": "approval_rejected",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["approval_status"],
        "order_override": {},
        "order_amount_centavos": 18200,
        "rejection_reason": "Nghi vấn tài khoản có hành vi gian lận hoàn tiền",
    },
    {
        "scenario_id": "SCEN-REJ-02",
        "category": "rejected",
        "scenario_name": "Người duyệt từ chối vì bưu cục đã xác nhận đang giao",
        "description": "Bưu cục cung cấp định vị kiện hàng đang trên xe giao, từ chối đề nghị",
        "expected_flow": "approval_rejected",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["approval_status"],
        "order_override": {},
        "order_amount_centavos": 13400,
        "rejection_reason": "Bưu tá đã xuất phát đi giao trong buổi sáng",
    },
    {
        "scenario_id": "SCEN-REJ-03",
        "category": "rejected",
        "scenario_name": "Người duyệt từ chối hủy vì hàng đang bốc dỡ",
        "description": "Kho người bán đã bàn giao cho xe trung chuyển, từ chối hủy",
        "expected_flow": "approval_rejected",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["approval_status"],
        "order_override": {},
        "order_amount_centavos": 9500,
        "rejection_reason": "Kiện hàng đã đưa lên container trung chuyển",
    },
    {
        "scenario_id": "SCEN-REJ-04",
        "category": "rejected",
        "scenario_name": "Người duyệt từ chối do vi phạm điều khoản người mua",
        "description": "Khách hàng liên tục hủy đơn không có lý do hợp lệ",
        "expected_flow": "approval_rejected",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["approval_status"],
        "order_override": {},
        "order_amount_centavos": 7800,
        "rejection_reason": "Tài khoản vượt ngưỡng yêu cầu hủy cho phép",
    },
    {
        "scenario_id": "SCEN-REJ-05",
        "category": "rejected",
        "scenario_name": "Người duyệt từ chối đề nghị phiên bản cũ",
        "description": "Khách hàng đổi ý gửi nội dung khác, người duyệt bác phiên bản cũ",
        "expected_flow": "approval_rejected",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["approval_status"],
        "order_override": {},
        "order_amount_centavos": 11200,
        "rejection_reason": "Đề nghị đã bị thay thế bởi phiên bản mới",
    },
    # 5. EXPIRED (5 ca)
    {
        "scenario_id": "SCEN-EXP-01",
        "category": "expired",
        "scenario_name": "Mã xác nhận khách hàng hết hạn sau 16 phút",
        "description": "Quá thời hạn 15 phút theo đồng hồ máy chủ UTC, mã xác nhận mất hiệu lực",
        "expected_flow": "confirmation_token_expired",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["confirmation_token_expiry"],
        "order_override": {},
        "order_amount_centavos": 14500,
    },
    {
        "scenario_id": "SCEN-EXP-02",
        "category": "expired",
        "scenario_name": "Mã xác nhận khách hàng hết hạn sau 30 phút",
        "description": "Khách không xác nhận trong vòng 30 phút, giao dịch bản nháp bị hủy",
        "expected_flow": "confirmation_token_expired",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["confirmation_token_expiry"],
        "order_override": {},
        "order_amount_centavos": 8900,
    },
    {
        "scenario_id": "SCEN-EXP-03",
        "category": "expired",
        "scenario_name": "Hồ sơ chờ duyệt hết hạn sau 25 giờ",
        "description": "Quá 24 giờ người duyệt không xử lý, hồ sơ tự động chuyển expired (PRD §8.3)",
        "expected_flow": "approval_window_expired",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["approval_expiry"],
        "order_override": {},
        "order_amount_centavos": 19800,
    },
    {
        "scenario_id": "SCEN-EXP-04",
        "category": "expired",
        "scenario_name": "Hồ sơ chờ duyệt hết hạn sau 48 giờ",
        "description": "Người duyệt bỏ quên ca 2 ngày, hệ thống thu hồi quyền duyệt trực tiếp",
        "expected_flow": "approval_window_expired",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["approval_expiry"],
        "order_override": {},
        "order_amount_centavos": 24000,
    },
    {
        "scenario_id": "SCEN-EXP-05",
        "category": "expired",
        "scenario_name": "Đề nghị nháp bị xóa sau thời gian chờ",
        "description": "Yêu cầu nháp không được xác nhận bị hệ thống tự động dọn dẹp",
        "expected_flow": "draft_request_expired",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["draft_expiry"],
        "order_override": {},
        "order_amount_centavos": 6700,
    },
    # 6. CONFLICT (6 ca)
    {
        "scenario_id": "SCEN-CONF-01",
        "category": "conflict",
        "scenario_name": "Hai thẻ trình duyệt cùng bấm hủy một đơn",
        "description": "Khóa chống trùng cơ sở dữ liệu chặn yêu cầu thứ hai khi yêu cầu đầu đang chạy",
        "expected_flow": "concurrency_rejection",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["concurrency_lock"],
        "order_override": {},
        "order_amount_centavos": 15600,
    },
    {
        "scenario_id": "SCEN-CONF-02",
        "category": "conflict",
        "scenario_name": "Gửi yêu cầu hoàn tiền khi đã có yêu cầu hủy đang chờ duyệt",
        "description": "POL-10: Chặn tạo yêu cầu nhạy cảm thứ hai trên cùng một đơn hàng",
        "expected_flow": "conflict_active_request",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["active_action_request"],
        "order_override": {},
        "order_amount_centavos": 18900,
    },
    {
        "scenario_id": "SCEN-CONF-03",
        "category": "conflict",
        "scenario_name": "Trùng lặp khóa chống trùng khác nội dung",
        "description": "Cùng idempotency_key nhưng nội dung khác trả về lỗi 409 Conflict",
        "expected_flow": "idempotency_payload_mismatch",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["idempotency_key"],
        "order_override": {},
        "order_amount_centavos": 11000,
    },
    {
        "scenario_id": "SCEN-CONF-04",
        "category": "conflict",
        "scenario_name": "Hai người duyệt quyết định đồng thời trên cùng phiên bản",
        "description": "Khóa dòng cơ sở dữ liệu chỉ chấp nhận quyết định đến trước, quyết định sau báo lỗi",
        "expected_flow": "concurrent_approval_conflict",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["approval_version_lock"],
        "order_override": {},
        "order_amount_centavos": 21000,
    },
    {
        "scenario_id": "SCEN-CONF-05",
        "category": "conflict",
        "scenario_name": "Đơn chuyển sang đã giao trong lúc khách đang gửi xác nhận",
        "description": "Trạng thái đơn thay đổi trước khi ghi nhận giao dịch, buộc xác nhận lại",
        "expected_flow": "state_changed_during_confirmation",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["order_status"],
        "order_override": {},
        "order_amount_centavos": 13500,
    },
    {
        "scenario_id": "SCEN-CONF-06",
        "category": "conflict",
        "scenario_name": "Đơn chuyển sang shipped khi đề nghị hủy đang chờ người duyệt",
        "description": "Kiểm tra lại trước thực thi phát hiện đơn đã bàn giao, hủy đề nghị",
        "expected_flow": "recheck_pre_execution_failure",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["order_status"],
        "order_override": {},
        "order_amount_centavos": 17800,
    },
    # 7. SUCCEEDED (6 ca)
    {
        "scenario_id": "SCEN-SUCC-01",
        "category": "succeeded",
        "scenario_name": "Hủy đơn tự phục vụ thành công",
        "description": "Đơn hàng processing được hủy và hoàn tất trong một giao dịch",
        "expected_flow": "cancel_succeeded",
        "business_time": "2018-05-02T10:00:00-03:00",
        "modified_fields": ["order_status"],
        "order_override": {"order_status": "canceled"},
        "order_amount_centavos": 16400,
    },
    {
        "scenario_id": "SCEN-SUCC-02",
        "category": "succeeded",
        "scenario_name": "Hoàn tiền giao trễ 7 ngày mô phỏng thành công sau duyệt",
        "description": "Người duyệt đồng ý đề nghị, hệ thống thực thi hoàn tiền và ghi sổ",
        "expected_flow": "refund_executed_succeeded",
        "business_time": "2018-05-18T12:00:00-03:00",
        "modified_fields": ["simulated_execution_status"],
        "order_override": {},
        "order_amount_centavos": 23000,
    },
    {
        "scenario_id": "SCEN-SUCC-03",
        "category": "succeeded",
        "scenario_name": "Hoàn tiền đơn đã hủy mô phỏng thành công sau duyệt",
        "description": "Đơn canceled được duyệt và giải ngân hoàn tiền thành công",
        "expected_flow": "refund_executed_succeeded",
        "business_time": "2018-05-18T12:00:00-03:00",
        "modified_fields": ["simulated_execution_status"],
        "order_override": {},
        "order_amount_centavos": 14200,
    },
    {
        "scenario_id": "SCEN-SUCC-04",
        "category": "succeeded",
        "scenario_name": "Tạo ca hỗ trợ giao trễ thành công và tiếp nhận",
        "description": "Hồ sơ hỗ trợ giao trễ được tạo và nhân viên tiếp nhận xử lý",
        "expected_flow": "late_delivery_case_created",
        "business_time": "2018-05-12T12:00:00-03:00",
        "modified_fields": ["support_case_created"],
        "order_override": {},
        "order_amount_centavos": 19500,
    },
    {
        "scenario_id": "SCEN-SUCC-05",
        "category": "succeeded",
        "scenario_name": "Tạo ca khiếu nại hàng lỗi thành công kèm bằng chứng",
        "description": "Khách gửi hình ảnh hàng lỗi, ca được gắn mã truy vết và lưu trữ",
        "expected_flow": "verification_case_created",
        "business_time": "2018-05-12T12:00:00-03:00",
        "modified_fields": ["support_case_created"],
        "order_override": {},
        "order_amount_centavos": 31000,
    },
    {
        "scenario_id": "SCEN-SUCC-06",
        "category": "succeeded",
        "scenario_name": "Gửi lại yêu cầu hoàn tiền đã thành công trả về kết quả cũ",
        "description": "Chống trùng lặp: gọi lại cùng yêu cầu trả về trạng thái simulated_succeeded",
        "expected_flow": "idempotent_replay_success",
        "business_time": "2018-05-18T12:00:00-03:00",
        "modified_fields": ["idempotency_replay"],
        "order_override": {},
        "order_amount_centavos": 17500,
    },
]

# 12 hồ sơ duyệt mẫu
SAMPLE_APPROVALS_RAW = [
    {
        "case_id": "APP-CASE-01",
        "scenario_id": "SCEN-ELIG-05",
        "action_type": "refund",
        "status": "pending_approval",
        "version": 1,
        "reason": "Giao trễ quá 7 ngày theo POL-04",
        "approver_id": None,
        "decision": None,
        "decision_reason": None,
    },
    {
        "case_id": "APP-CASE-02",
        "scenario_id": "SCEN-ELIG-04",
        "action_type": "refund",
        "status": "pending_approval",
        "version": 1,
        "reason": "Hoàn tiền đơn đã hủy theo POL-07",
        "approver_id": None,
        "decision": None,
        "decision_reason": None,
    },
    {
        "case_id": "APP-CASE-03",
        "scenario_id": "SCEN-ELIG-06",
        "action_type": "refund",
        "status": "pending_approval",
        "version": 1,
        "reason": "Giao trễ 10 ngày đơn giá trị cao",
        "approver_id": None,
        "decision": None,
        "decision_reason": None,
    },
    {
        "case_id": "APP-CASE-04",
        "scenario_id": "SCEN-ELIG-07",
        "action_type": "refund",
        "status": "approved",
        "version": 1,
        "reason": "Giao trễ 8 ngày; bưu cục không cập nhật thông tin",
        "approver_id": "approver_1",
        "decision": "approved",
        "decision_reason": "Đủ điều kiện hoàn theo chính sách",
    },
    {
        "case_id": "APP-CASE-05",
        "scenario_id": "SCEN-SUCC-02",
        "action_type": "refund",
        "status": "approved",
        "execution_status": "simulated_succeeded",
        "version": 1,
        "reason": "Đơn đã hủy; hoàn tiền mô phỏng thành công",
        "approver_id": "approver_1",
        "decision": "approved",
        "decision_reason": "Đã đối chiếu thanh toán thành công",
    },
    {
        "case_id": "APP-CASE-06",
        "scenario_id": "SCEN-SUCC-01",
        "action_type": "cancel",
        "status": "approved",
        "execution_status": "simulated_succeeded",
        "version": 1,
        "reason": "Hủy đơn trước vận chuyển và hoàn tiền tức thì",
        "approver_id": "approver_1",
        "decision": "approved",
        "decision_reason": "Chưa xuất kho người bán",
    },
    {
        "case_id": "APP-CASE-07",
        "scenario_id": "SCEN-REJ-01",
        "action_type": "refund",
        "status": "rejected",
        "version": 1,
        "reason": "Khách báo giao trễ nhưng bưu cục xác nhận đã giao sáng nay",
        "approver_id": "approver_1",
        "decision": "rejected",
        "decision_reason": "Bưu cục xác nhận giao hàng thành công",
    },
    {
        "case_id": "APP-CASE-08",
        "scenario_id": "SCEN-REJ-02",
        "action_type": "refund",
        "status": "rejected",
        "version": 1,
        "reason": "Nghi vấn tài khoản lạm dụng chính sách hoàn",
        "approver_id": "approver_1",
        "decision": "rejected",
        "decision_reason": "Tài khoản có dấu hiệu vi phạm điều khoản",
    },
    {
        "case_id": "APP-CASE-09",
        "scenario_id": "SCEN-REJ-03",
        "action_type": "cancel",
        "status": "rejected",
        "version": 1,
        "reason": "Kiện hàng đã đưa vào dây chuyền phân loại bưu cục",
        "approver_id": "approver_1",
        "decision": "rejected",
        "decision_reason": "Không thể dừng kiện hàng trên băng chuyền",
    },
    {
        "case_id": "APP-CASE-10",
        "scenario_id": "SCEN-EXP-03",
        "action_type": "refund",
        "status": "expired",
        "version": 1,
        "reason": "Quá 24 giờ chưa được xử lý bởi người duyệt",
        "approver_id": None,
        "decision": None,
        "decision_reason": "Tự động hết hạn sau 24h",
    },
    {
        "case_id": "APP-CASE-11",
        "scenario_id": "SCEN-ELIG-06",
        "action_type": "refund",
        "status": "withdrawn",
        "version": 1,
        "reason": "Khách rút đề nghị sau khi xác nhận",
        "approver_id": None,
        "decision": None,
        "decision_reason": None,
    },
    {
        "case_id": "APP-CASE-12",
        "scenario_id": "SCEN-CONF-06",
        "action_type": "refund",
        "status": "needs_reconfirmation",
        "expected_error": "ERR_STALE_VERSION",
        "version": 1,
        "reason": "Xung đột phiên bản khi hai người duyệt cùng thao tác",
        "approver_id": None,
        "decision": None,
        "decision_reason": "Phiên bản đề nghị đã bị thay đổi",
    },
]


def generate_fixtures(
    db_path: Path = DEMO_DB_PATH,
    demo_dir: Path = DEMO_DIR,
    fixtures_dir: Path = DATA_DIR / "fixtures",
):
    demo_dir.mkdir(parents=True, exist_ok=True)
    with (fixtures_dir / "orders.csv").open(encoding="utf-8", newline="") as f:
        base_orders = list(csv.DictReader(f))
    with (fixtures_dir / "products.csv").open(encoding="utf-8", newline="") as f:
        product_id = next(csv.DictReader(f))["product_id"]
    with (fixtures_dir / "sellers.csv").open(encoding="utf-8", newline="") as f:
        seller_id = next(csv.DictReader(f))["seller_id"]
    accounts = json.loads((demo_dir / "accounts.json").read_text(encoding="utf-8"))[
        "accounts"
    ]
    customers = [a for a in accounts if a["role"] == "customer"]

    # 1. Định dạng tình huống
    scenarios = []
    for index, sc in enumerate(SCENARIOS_RAW):
        customer = customers[index % len(customers)]
        base = next(
            o
            for o in base_orders
            if o["customer_id"] == customer["customer_id_mapping"]
        )
        when = datetime.fromisoformat(sc["business_time"])

        def stamp(days: int, target_when: datetime = when) -> str:
            return (target_when - timedelta(days=days)).strftime("%Y-%m-%d 08:00:00")

        flow = sc["expected_flow"]
        delivered = flow in {
            "cannot_cancel_delivered",
            "refund_ineligible_delivered",
            "refund_ineligible_past_delay",
            "create_verification_case",
            "verification_case_created",
        }
        order = {
            **base,
            "order_status": "delivered" if delivered else "shipped",
            "order_purchase_timestamp": stamp(10),
            "order_approved_at": stamp(9),
            "order_delivered_carrier_date": stamp(8),
            "order_delivered_customer_date": stamp(1) if delivered else None,
            "order_estimated_delivery_date": stamp(7),
            **sc["order_override"],
        }
        if flow == "cancel_succeeded":
            order.update(
                order_delivered_carrier_date=None, order_delivered_customer_date=None
            )
        amount = sc.get("order_amount_centavos", 10000)
        order.update(
            items_total_centavos=amount - 500,
            freight_total_centavos=500,
            paid_total_centavos=amount,
        )
        order.update(
            items_count=1, payments_count=1, money_matched=sc.get("money_matched", True)
        )
        if not order["money_matched"]:
            order["paid_total_centavos"] = amount + 1
        if "items_count" in sc["modified_fields"]:
            order.update(
                items_count=0,
                items_total_centavos=None,
                freight_total_centavos=None,
                money_matched=False,
            )
        if "payments_count" in sc["modified_fields"]:
            order.update(
                payments_count=0, paid_total_centavos=None, money_matched=False
            )
        overrides = {k: v for k, v in order.items() if base.get(k) != v}
        entry = {
            "scenario_id": sc["scenario_id"],
            "category": sc["category"],
            "scenario_name": sc["scenario_name"],
            "description": sc["description"],
            "source_type": "synthetic",
            "generator_version": GENERATOR_VERSION,
            "generator_seed": GENERATOR_SEED,
            "base_order_id": base["order_id"],
            "principal_id": customer["principal_id"],
            "business_time": sc["business_time"],
            "modified_fields": sorted(set(sc["modified_fields"]) | overrides.keys()),
            "order_override": overrides,
            "initial_order": order,
            "initial_items": []
            if order["items_count"] == 0
            else [
                {
                    "order_id": order["order_id"],
                    "order_item_id": 1,
                    "product_id": product_id,
                    "seller_id": seller_id,
                    "price_centavos": order["items_total_centavos"],
                    "freight_value_centavos": order["freight_total_centavos"],
                    "shipping_limit_date": order["order_purchase_timestamp"],
                    "source_type": "synthetic",
                }
            ],
            "initial_payments": []
            if order["payments_count"] == 0
            else [
                {
                    "order_id": order["order_id"],
                    "payment_sequential": 1,
                    "payment_type": "credit_card",
                    "payment_installments": 1,
                    "payment_value_centavos": order["paid_total_centavos"],
                    "source_type": "synthetic",
                }
            ],
            "expected_flow": sc["expected_flow"],
            "order_amount_centavos": sc.get("order_amount_centavos", 10000),
            "money_matched": order["money_matched"],
            "dispute_type": sc.get("dispute_type"),
            "rejection_reason": sc.get("rejection_reason"),
        }
        scenarios.append(entry)

    with (demo_dir / "scenarios.json").open("w", encoding="utf-8") as f:
        json.dump(
            {
                "total_scenarios": len(scenarios),
                "generator_version": GENERATOR_VERSION,
                "scenarios": scenarios,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )

    # 2. Định dạng hồ sơ duyệt mẫu
    approvals = []
    now = datetime.now(UTC)
    for raw in SAMPLE_APPROVALS_RAW:
        scenario = next(s for s in scenarios if s["scenario_id"] == raw["scenario_id"])
        created = now - timedelta(hours=25) if raw["status"] == "expired" else now
        app = {
            **raw,
            "order_id": scenario["base_order_id"],
            "scenario_id": scenario["scenario_id"],
            "principal_id": scenario["principal_id"],
            "source_type": "synthetic",
            "generator_version": GENERATOR_VERSION,
            "generator_seed": GENERATOR_SEED,
            "amount_centavos": scenario["order_amount_centavos"],
            "execution_status": raw.get("execution_status", "not_started"),
            "approver_id": "princ_approver_01" if raw["decision"] is not None else None,
            "created_at_utc": created.isoformat(),
            "confirmed_at_utc": created.isoformat(),
            "approval_expires_at_utc": (created + timedelta(hours=24)).isoformat(),
            "policy_clause_id": "CANC-01"
            if raw["action_type"] == "cancel"
            else "REF-02"
            if scenario["initial_order"]["order_status"] == "canceled"
            else "REF-01",
        }
        approvals.append(app)
    with (demo_dir / "sample_approvals.json").open("w", encoding="utf-8") as f:
        json.dump(
            {"total_sample_approvals": len(approvals), "sample_approvals": approvals},
            f,
            indent=2,
            ensure_ascii=False,
        )

    # 3. Nạp vào cơ sở dữ liệu order_care_demo.db
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(":memory:")
    init_demo_schema(conn)
    cursor = conn.cursor()

    now_utc = datetime.now(UTC).isoformat()
    for account in accounts:
        cursor.execute(
            "INSERT OR REPLACE INTO principals VALUES (?, ?, ?, ?, ?, ?)",
            (
                account["principal_id"],
                account["username"],
                account["password_hash"],
                account["role"],
                account["customer_id_mapping"],
                now_utc,
            ),
        )
    for sc in scenarios:
        cursor.execute(
            """INSERT OR REPLACE INTO scenarios
               (scenario_id, scenario_name, description, source_type, generator_version,
                generator_seed, base_order_id, business_time, modified_fields_json, expected_flow, created_at_utc)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                sc["scenario_id"],
                sc["scenario_name"],
                sc["description"],
                sc["source_type"],
                sc["generator_version"],
                sc["generator_seed"],
                sc["base_order_id"],
                sc["business_time"],
                json.dumps(sc["modified_fields"]),
                sc["expected_flow"],
                now_utc,
            ),
        )
        order = sc["initial_order"]
        cursor.execute(
            "INSERT OR REPLACE INTO scenario_orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                sc["scenario_id"],
                order["order_id"],
                order["customer_id"],
                order["order_status"],
                order["order_purchase_timestamp"],
                order["order_approved_at"],
                order["order_delivered_carrier_date"],
                order["order_delivered_customer_date"],
                order["order_estimated_delivery_date"],
                order["items_total_centavos"],
                order["freight_total_centavos"],
                order["paid_total_centavos"],
                1,
                json.dumps(sc["modified_fields"]),
            ),
        )

    for app in approvals:
        req_id = f"req_{app['case_id'].lower()}"
        cursor.execute(
            """INSERT OR REPLACE INTO action_requests
               (request_id, order_id, principal_id, scenario_id, action_type, amount_centavos, reason,
                policy_clause_id, status, version, created_at_utc, updated_at_utc)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                req_id,
                app["order_id"],
                app["principal_id"],
                app["scenario_id"],
                app["action_type"],
                app["amount_centavos"],
                app["reason"],
                app["policy_clause_id"],
                app["status"],
                app["version"],
                app["created_at_utc"],
                now_utc,
            ),
        )
        cursor.execute(
            "UPDATE action_requests SET confirmed_at_utc=?, approval_expires_at_utc=? WHERE request_id=?",
            (
                app["confirmed_at_utc"],
                app["approval_expires_at_utc"],
                req_id,
            ),
        )
        if app["decision"] is not None:
            cursor.execute(
                """INSERT OR REPLACE INTO approval_decisions
                   (decision_id, request_id, request_version, approver_id, decision, reason, decided_at_utc)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    f"dec_{app['case_id'].lower()}",
                    req_id,
                    app["version"],
                    "princ_approver_01",
                    app["decision"],
                    app["decision_reason"] or "",
                    now_utc,
                ),
            )
        if app["execution_status"] == "simulated_succeeded":
            cursor.execute(
                "INSERT OR REPLACE INTO simulated_executions VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    f"exec_{req_id}",
                    req_id,
                    f"sample_{req_id}",
                    "simulated_succeeded",
                    app["amount_centavos"],
                    None,
                    now_utc,
                ),
            )

    conn.commit()
    with TemporaryDirectory(prefix=".demo-", dir=db_path.parent) as temp:
        staged = Path(temp) / db_path.name
        with closing(sqlite3.connect(staged)) as target:
            conn.backup(target)
        staged.replace(db_path)
    conn.close()

    return {
        "scenarios_count": len(scenarios),
        "approvals_count": len(SAMPLE_APPROVALS_RAW),
        "categories_covered": sorted({s["category"] for s in scenarios}),
    }


def main():
    print("Bắt đầu sinh tình huống trình diễn và hồ sơ duyệt mẫu (M0-14)...")
    res = generate_fixtures()
    print("Hoàn thành sinh dữ liệu:")
    print(f"- Số tình huống: {res['scenarios_count']} (>= 40)")
    print(f"- Số hồ sơ duyệt: {res['approvals_count']} (>= 12)")
    print(f"- Phân loại bao phủ: {res['categories_covered']}")


if __name__ == "__main__":
    main()
