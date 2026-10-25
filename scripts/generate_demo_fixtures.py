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

import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from order_care.core.data_layer import DEMO_DB_PATH, init_demo_schema

DATA_DIR = ROOT / "data"
DEMO_DIR = DATA_DIR / "demo"
SCENARIOS_JSON_PATH = DEMO_DIR / "scenarios.json"
APPROVALS_JSON_PATH = DEMO_DIR / "sample_approvals.json"

GENERATOR_VERSION = "1.0.0"
GENERATOR_SEED = 20261025

CATEGORIES = [
    "eligible", "ineligible", "needs_review",
    "rejected", "expired", "conflict", "succeeded"
]

# Danh sách 43 tình huống chi tiết
SCENARIOS_RAW = [
    # 1. ELIGIBLE (7 ca)
    {
        "scenario_id": "SCEN-ELIG-01", "category": "eligible",
        "scenario_name": "Hủy đơn đang approved chưa bàn giao bưu cục",
        "description": "Đơn hàng đã được duyệt thanh toán, người bán chưa gửi bưu cục, tiền khớp",
        "base_order_id": "00010242fe8c5a6d1ba2dd792cb16214", "expected_flow": "cancel_self_service",
        "business_time": "2018-05-02T10:00:00-03:00",
        "modified_fields": ["order_status", "order_delivered_carrier_date"],
        "order_override": {"order_status": "approved", "order_delivered_carrier_date": None, "order_delivered_customer_date": None},
        "order_amount_centavos": 7219,
    },
    {
        "scenario_id": "SCEN-ELIG-02", "category": "eligible",
        "scenario_name": "Hủy đơn đang processing chưa bàn giao bưu cục",
        "description": "Đơn hàng đang đóng gói tại kho, chưa có mốc bàn giao vận chuyển",
        "base_order_id": "00018f77f2f0320c557190d7a144bdd3", "expected_flow": "cancel_self_service",
        "business_time": "2018-05-02T10:00:00-03:00",
        "modified_fields": ["order_status", "order_delivered_carrier_date"],
        "order_override": {"order_status": "processing", "order_delivered_carrier_date": None, "order_delivered_customer_date": None},
        "order_amount_centavos": 25983,
    },
    {
        "scenario_id": "SCEN-ELIG-03", "category": "eligible",
        "scenario_name": "Hủy đơn vừa tạo created có thanh toán hợp lệ",
        "description": "Đơn mới tạo, tiền đối chiếu khớp, chưa điều phối kho",
        "base_order_id": "000229ec398224ef6ca0657da4fc703e", "expected_flow": "cancel_self_service",
        "business_time": "2018-05-02T10:00:00-03:00",
        "modified_fields": ["order_status", "order_delivered_carrier_date"],
        "order_override": {"order_status": "created", "order_delivered_carrier_date": None, "order_delivered_customer_date": None},
        "order_amount_centavos": 21687,
    },
    {
        "scenario_id": "SCEN-ELIG-04", "category": "eligible",
        "scenario_name": "Hoàn tiền cho đơn hàng đã hủy canceled",
        "description": "Đơn hàng đã hủy trước đó và có khoản thanh toán khớp chưa hoàn",
        "base_order_id": "00042447477150c239459a93077e6962", "expected_flow": "refund_canceled_order",
        "business_time": "2018-05-02T10:00:00-03:00",
        "modified_fields": ["order_status", "order_delivered_customer_date"],
        "order_override": {"order_status": "canceled", "order_delivered_customer_date": None},
        "order_amount_centavos": 3584,
    },
    {
        "scenario_id": "SCEN-ELIG-05", "category": "eligible",
        "scenario_name": "Hoàn tiền giao trễ đúng ranh giới 7 ngày",
        "description": "Đơn hàng shipped chưa giao, business_time = ngày hẹn + đúng 7 ngày",
        "base_order_id": "00048cc3ae777c65dbb7d2a064811aef", "expected_flow": "refund_overdue_7_days",
        "business_time": "2018-05-17T12:00:00-03:00",
        "modified_fields": ["order_status", "order_delivered_customer_date", "order_estimated_delivery_date"],
        "order_override": {"order_status": "shipped", "order_delivered_customer_date": None, "order_estimated_delivery_date": "2018-05-10 00:00:00"},
        "order_amount_centavos": 14930,
    },
    {
        "scenario_id": "SCEN-ELIG-06", "category": "eligible",
        "scenario_name": "Hoàn tiền giao trễ 10 ngày",
        "description": "Đơn hàng shipped chưa giao, business_time = ngày hẹn + 10 ngày",
        "base_order_id": "00054e7431b35b652889d45089862380", "expected_flow": "refund_overdue_7_days",
        "business_time": "2018-05-20T12:00:00-03:00",
        "modified_fields": ["order_status", "order_delivered_customer_date", "order_estimated_delivery_date"],
        "order_override": {"order_status": "shipped", "order_delivered_customer_date": None, "order_estimated_delivery_date": "2018-05-10 00:00:00"},
        "order_amount_centavos": 28456,
    },
    {
        "scenario_id": "SCEN-ELIG-07", "category": "eligible",
        "scenario_name": "Hoàn tiền giao trễ 14 ngày",
        "description": "Đơn hàng shipped chưa giao, business_time = ngày hẹn + 14 ngày",
        "base_order_id": "000576fe39ea3e9a8e0b2414f85f9d42", "expected_flow": "refund_overdue_7_days",
        "business_time": "2018-05-24T12:00:00-03:00",
        "modified_fields": ["order_status", "order_delivered_customer_date", "order_estimated_delivery_date"],
        "order_override": {"order_status": "shipped", "order_delivered_customer_date": None, "order_estimated_delivery_date": "2018-05-10 00:00:00"},
        "order_amount_centavos": 15850,
    },

    # 2. INELIGIBLE (7 ca)
    {
        "scenario_id": "SCEN-INEL-01", "category": "ineligible",
        "scenario_name": "Chặn tự hủy khi đã bàn giao vận chuyển shipped",
        "description": "Đơn hàng đã bàn giao đơn vị vận chuyển (POL-06), không cho tự hủy",
        "base_order_id": "0005a1a1728c3615a0c2666da99a1801", "expected_flow": "cannot_cancel_shipped",
        "business_time": "2018-05-05T12:00:00-03:00",
        "modified_fields": ["order_status", "order_delivered_carrier_date"],
        "order_override": {"order_status": "shipped", "order_delivered_carrier_date": "2018-05-04 10:00:00"},
        "order_amount_centavos": 12890,
    },
    {
        "scenario_id": "SCEN-INEL-02", "category": "ineligible",
        "scenario_name": "Chặn tự hủy khi đơn đã giao delivered",
        "description": "Đơn hàng đã giao thành công tới tay khách, không thuộc diện hủy",
        "base_order_id": "00061f2a7bcac6da63626e5e577d774f", "expected_flow": "cannot_cancel_delivered",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": [], "order_override": {}, "order_amount_centavos": 8900,
    },
    {
        "scenario_id": "SCEN-INEL-03", "category": "ineligible",
        "scenario_name": "Chặn hoàn tiền khi đơn đã giao đúng hạn",
        "description": "Đơn hàng đã giao đúng hẹn, khách hỏi hoàn tiền bị từ chối",
        "base_order_id": "0006ec9db01a64e59a68b2c340bf45da", "expected_flow": "refund_ineligible_delivered",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": [], "order_override": {}, "order_amount_centavos": 11500,
    },
    {
        "scenario_id": "SCEN-INEL-04", "category": "ineligible",
        "scenario_name": "Chặn hoàn tiền khi đơn đã giao dù lịch sử từng giao trễ",
        "description": "Đơn giao trễ 3 ngày nhưng đã nhận hàng thành công (POL-02)",
        "base_order_id": "0008288aa42be04586dacbeaaf753f42", "expected_flow": "refund_ineligible_past_delay",
        "business_time": "2018-05-20T12:00:00-03:00",
        "modified_fields": ["order_estimated_delivery_date"],
        "order_override": {"order_estimated_delivery_date": "2018-05-05 00:00:00"},
        "order_amount_centavos": 15000,
    },
    {
        "scenario_id": "SCEN-INEL-05", "category": "ineligible",
        "scenario_name": "Chặn hoàn tiền khi đơn chưa quá hạn giao dự kiến",
        "description": "Đang trong thời hạn giao hàng (business_time = ngày hẹn), chưa trễ",
        "base_order_id": "00097f30def4c5f7779f0daec293c873", "expected_flow": "refund_ineligible_on_time",
        "business_time": "2018-05-10T20:00:00-03:00",
        "modified_fields": ["order_status", "order_delivered_customer_date", "order_estimated_delivery_date"],
        "order_override": {"order_status": "shipped", "order_delivered_customer_date": None, "order_estimated_delivery_date": "2018-05-10 00:00:00"},
        "order_amount_centavos": 18900,
    },
    {
        "scenario_id": "SCEN-INEL-06", "category": "ineligible",
        "scenario_name": "Chặn hoàn tiền khi giao trễ 1 ngày (dưới 7 ngày)",
        "description": "Trễ 1 ngày chỉ cho phép tạo hồ sơ giao trễ (POL-03), không hoàn tiền",
        "base_order_id": "000a50e2b8fe2b670ad418c445b20e05", "expected_flow": "late_delivery_support_case_only",
        "business_time": "2018-05-11T12:00:00-03:00",
        "modified_fields": ["order_status", "order_delivered_customer_date", "order_estimated_delivery_date"],
        "order_override": {"order_status": "shipped", "order_delivered_customer_date": None, "order_estimated_delivery_date": "2018-05-10 00:00:00"},
        "order_amount_centavos": 10500,
    },
    {
        "scenario_id": "SCEN-INEL-07", "category": "ineligible",
        "scenario_name": "Chặn hoàn tiền khi giao trễ 6 ngày (ranh giới dưới 7 ngày)",
        "description": "Trễ 6 ngày chưa đủ điều kiện 7 ngày của POL-04, từ chối đề nghị hoàn",
        "base_order_id": "000b4f2522d635237ba0c10f2709313d", "expected_flow": "late_delivery_support_case_only",
        "business_time": "2018-05-16T23:59:59-03:00",
        "modified_fields": ["order_status", "order_delivered_customer_date", "order_estimated_delivery_date"],
        "order_override": {"order_status": "shipped", "order_delivered_customer_date": None, "order_estimated_delivery_date": "2018-05-10 00:00:00"},
        "order_amount_centavos": 14200,
    },

    # 3. NEEDS_REVIEW (7 ca)
    {
        "scenario_id": "SCEN-REV-01", "category": "needs_review",
        "scenario_name": "Đơn hàng bị lệch tiền giữa thanh toán và dòng hàng",
        "description": "Tổng thanh toán lệch 100 centavos so với mặt hàng (POL-09)",
        "base_order_id": "000c3e66110ad301f961b3924047a273", "expected_flow": "handoff_money_mismatch",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": ["money_reconciled"], "order_override": {},
        "order_amount_centavos": 12500, "money_matched": False,
    },
    {
        "scenario_id": "SCEN-REV-02", "category": "needs_review",
        "scenario_name": "Đơn hàng thiếu dòng sản phẩm trong bảng items",
        "description": "Đơn không có bản ghi dòng hàng, chuyển nhân viên kiểm tra giỏ hàng",
        "base_order_id": "000e30f14144360341793740e6988898", "expected_flow": "handoff_missing_items",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": ["items_count"], "order_override": {},
        "order_amount_centavos": 0, "money_matched": False,
    },
    {
        "scenario_id": "SCEN-REV-03", "category": "needs_review",
        "scenario_name": "Đơn hàng thiếu bản ghi thanh toán",
        "description": "Đơn hàng không có dòng thanh toán trong bảng payments",
        "base_order_id": "000e30f14144360341793740e6988899", "expected_flow": "handoff_missing_payments",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": ["payments_count"], "order_override": {},
        "order_amount_centavos": 0, "money_matched": False,
    },
    {
        "scenario_id": "SCEN-REV-04", "category": "needs_review",
        "scenario_name": "Đơn hàng ở trạng thái bất thường unavailable",
        "description": "Đơn bị nhà bán đình chỉ hoặc không cung ứng được (POL-09)",
        "base_order_id": "001150a353b1154c12643a7587756ebf", "expected_flow": "handoff_unavailable_status",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": ["order_status"], "order_override": {"order_status": "unavailable"},
        "order_amount_centavos": 8900,
    },
    {
        "scenario_id": "SCEN-REV-05", "category": "needs_review",
        "scenario_name": "Tranh chấp ghi nhận đã giao nhưng khách chưa nhận",
        "description": "Khách khiếu nại chưa nhận được kiện hàng dù hệ thống ghi delivered (POL-08)",
        "base_order_id": "0011d82c4b53e22e84023405fb467ed7", "expected_flow": "create_verification_case",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": ["dispute_type"], "order_override": {},
        "order_amount_centavos": 15400, "dispute_type": "delivered_not_received",
    },
    {
        "scenario_id": "SCEN-REV-06", "category": "needs_review",
        "scenario_name": "Khách khiếu nại nhận hàng bể vỡ hư hỏng",
        "description": "Khách nhận hàng nhưng phản ánh hàng lỗi vỡ cần xác minh ảnh chụp (POL-08)",
        "base_order_id": "00125cb69e32e376f5713ded302a8042", "expected_flow": "create_verification_case",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": ["dispute_type"], "order_override": {},
        "order_amount_centavos": 23500, "dispute_type": "defective_item",
    },
    {
        "scenario_id": "SCEN-REV-07", "category": "needs_review",
        "scenario_name": "Khách khiếu nại thiếu phụ kiện kiện hàng",
        "description": "Khách mở kiện hàng thấy thiếu phụ kiện so với mô tả, chuyển nhân viên",
        "base_order_id": "00130c0ea85cafb60446cc474ba33803", "expected_flow": "create_verification_case",
        "business_time": "2018-05-10T12:00:00-03:00",
        "modified_fields": ["dispute_type"], "order_override": {},
        "order_amount_centavos": 9900, "dispute_type": "missing_item",
    },

    # 4. REJECTED (5 ca)
    {
        "scenario_id": "SCEN-REJ-01", "category": "rejected",
        "scenario_name": "Người duyệt từ chối hoàn tiền do nghi vấn bất thường",
        "description": "Đề nghị hoàn tiền bị từ chối kèm lý do bắt buộc từ người duyệt",
        "base_order_id": "00143d0f86d6fbd9f9b38ab440ac16f5", "expected_flow": "approval_rejected",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["approval_status"], "order_override": {},
        "order_amount_centavos": 18200, "rejection_reason": "Nghi vấn tài khoản có hành vi gian lận hoàn tiền",
    },
    {
        "scenario_id": "SCEN-REJ-02", "category": "rejected",
        "scenario_name": "Người duyệt từ chối vì bưu cục đã xác nhận đang giao",
        "description": "Bưu cục cung cấp định vị kiện hàng đang trên xe giao, từ chối đề nghị",
        "base_order_id": "00148d30e32b3f5c33f2ddcece141935", "expected_flow": "approval_rejected",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["approval_status"], "order_override": {},
        "order_amount_centavos": 13400, "rejection_reason": "Bưu tá đã xuất phát đi giao trong buổi sáng",
    },
    {
        "scenario_id": "SCEN-REJ-03", "category": "rejected",
        "scenario_name": "Người duyệt từ chối hủy vì hàng đang bốc dỡ",
        "description": "Kho người bán đã bàn giao cho xe trung chuyển, từ chối hủy",
        "base_order_id": "0015c0e142ac922e08040b3886413149", "expected_flow": "approval_rejected",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["approval_status"], "order_override": {},
        "order_amount_centavos": 9500, "rejection_reason": "Kiện hàng đã đưa lên container trung chuyển",
    },
    {
        "scenario_id": "SCEN-REJ-04", "category": "rejected",
        "scenario_name": "Người duyệt từ chối do vi phạm điều khoản người mua",
        "description": "Khách hàng liên tục hủy đơn không có lý do hợp lệ",
        "base_order_id": "0016dfedab5136a83344648792257d79", "expected_flow": "approval_rejected",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["approval_status"], "order_override": {},
        "order_amount_centavos": 7800, "rejection_reason": "Tài khoản vượt ngưỡng yêu cầu hủy cho phép",
    },
    {
        "scenario_id": "SCEN-REJ-05", "category": "rejected",
        "scenario_name": "Người duyệt từ chối đề nghị phiên bản cũ",
        "description": "Khách hàng đổi ý gửi nội dung khác, người duyệt bác phiên bản cũ",
        "base_order_id": "00171240974b4076c37b639157311713", "expected_flow": "approval_rejected",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["approval_status"], "order_override": {},
        "order_amount_centavos": 11200, "rejection_reason": "Đề nghị đã bị thay thế bởi phiên bản mới",
    },

    # 5. EXPIRED (5 ca)
    {
        "scenario_id": "SCEN-EXP-01", "category": "expired",
        "scenario_name": "Mã xác nhận khách hàng hết hạn sau 16 phút",
        "description": "Quá thời hạn 15 phút theo đồng hồ máy chủ UTC, mã xác nhận mất hiệu lực",
        "base_order_id": "0017992977e6d9804e3025877a11964f", "expected_flow": "confirmation_token_expired",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["confirmation_token_expiry"], "order_override": {},
        "order_amount_centavos": 14500,
    },
    {
        "scenario_id": "SCEN-EXP-02", "category": "expired",
        "scenario_name": "Mã xác nhận khách hàng hết hạn sau 30 phút",
        "description": "Khách không xác nhận trong vòng 30 phút, giao dịch bản nháp bị hủy",
        "base_order_id": "0018a1a3641b31526c7104b281f62c5e", "expected_flow": "confirmation_token_expired",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["confirmation_token_expiry"], "order_override": {},
        "order_amount_centavos": 8900,
    },
    {
        "scenario_id": "SCEN-EXP-03", "category": "expired",
        "scenario_name": "Hồ sơ chờ duyệt hết hạn sau 25 giờ",
        "description": "Quá 24 giờ người duyệt không xử lý, hồ sơ tự động chuyển expired (PRD §8.3)",
        "base_order_id": "0019c9aa86dd5b002c91861805564924", "expected_flow": "approval_window_expired",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["approval_expiry"], "order_override": {},
        "order_amount_centavos": 19800,
    },
    {
        "scenario_id": "SCEN-EXP-04", "category": "expired",
        "scenario_name": "Hồ sơ chờ duyệt hết hạn sau 48 giờ",
        "description": "Người duyệt bỏ quên ca 2 ngày, hệ thống thu hồi quyền duyệt trực tiếp",
        "base_order_id": "001ab477435f29918d2da9426f4369a4", "expected_flow": "approval_window_expired",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["approval_expiry"], "order_override": {},
        "order_amount_centavos": 24000,
    },
    {
        "scenario_id": "SCEN-EXP-05", "category": "expired",
        "scenario_name": "Đề nghị nháp bị xóa sau thời gian chờ",
        "description": "Yêu cầu nháp không được xác nhận bị hệ thống tự động dọn dẹp",
        "base_order_id": "001ac19495032b46085557e364a44dd2", "expected_flow": "draft_request_expired",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["draft_expiry"], "order_override": {},
        "order_amount_centavos": 6700,
    },

    # 6. CONFLICT (6 ca)
    {
        "scenario_id": "SCEN-CONF-01", "category": "conflict",
        "scenario_name": "Hai thẻ trình duyệt cùng bấm hủy một đơn",
        "description": "Khóa chống trùng cơ sở dữ liệu chặn yêu cầu thứ hai khi yêu cầu đầu đang chạy",
        "base_order_id": "001b22e50529d8469ad31b3eb320fa39", "expected_flow": "concurrency_rejection",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["concurrency_lock"], "order_override": {},
        "order_amount_centavos": 15600,
    },
    {
        "scenario_id": "SCEN-CONF-02", "category": "conflict",
        "scenario_name": "Gửi yêu cầu hoàn tiền khi đã có yêu cầu hủy đang chờ duyệt",
        "description": "POL-10: Chặn tạo yêu cầu nhạy cảm thứ hai trên cùng một đơn hàng",
        "base_order_id": "001b703e624d8f70a56b72ea98d2ab01", "expected_flow": "conflict_active_request",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["active_action_request"], "order_override": {},
        "order_amount_centavos": 18900,
    },
    {
        "scenario_id": "SCEN-CONF-03", "category": "conflict",
        "scenario_name": "Trùng lặp khóa chống trùng khác nội dung",
        "description": "Cùng idempotency_key nhưng nội dung khác trả về lỗi 409 Conflict",
        "base_order_id": "001c85de17a242c470b848b52834f4d2", "expected_flow": "idempotency_payload_mismatch",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["idempotency_key"], "order_override": {},
        "order_amount_centavos": 11000,
    },
    {
        "scenario_id": "SCEN-CONF-04", "category": "conflict",
        "scenario_name": "Hai người duyệt quyết định đồng thời trên cùng phiên bản",
        "description": "Khóa dòng cơ sở dữ liệu chỉ chấp nhận quyết định đến trước, quyết định sau báo lỗi",
        "base_order_id": "001d8f0e34a38dd47f8729ba524241e5", "expected_flow": "concurrent_approval_conflict",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["approval_version_lock"], "order_override": {},
        "order_amount_centavos": 21000,
    },
    {
        "scenario_id": "SCEN-CONF-05", "category": "conflict",
        "scenario_name": "Đơn chuyển sang đã giao trong lúc khách đang gửi xác nhận",
        "description": "Trạng thái đơn thay đổi trước khi ghi nhận giao dịch, buộc xác nhận lại",
        "base_order_id": "001e7d0f1e8bc3b091ab1e3026e98923", "expected_flow": "state_changed_during_confirmation",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["order_status"], "order_override": {},
        "order_amount_centavos": 13500,
    },
    {
        "scenario_id": "SCEN-CONF-06", "category": "conflict",
        "scenario_name": "Đơn chuyển sang shipped khi đề nghị hủy đang chờ người duyệt",
        "description": "Kiểm tra lại trước thực thi phát hiện đơn đã bàn giao, hủy đề nghị",
        "base_order_id": "001f7f142cf0c4030e5b51be7839a8e8", "expected_flow": "recheck_pre_execution_failure",
        "business_time": "2018-05-15T12:00:00-03:00",
        "modified_fields": ["order_status"], "order_override": {},
        "order_amount_centavos": 17800,
    },

    # 7. SUCCEEDED (6 ca)
    {
        "scenario_id": "SCEN-SUCC-01", "category": "succeeded",
        "scenario_name": "Hủy đơn tự phục vụ thành công",
        "description": "Đơn hàng processing được hủy và hoàn tất trong một giao dịch",
        "base_order_id": "00202e2c1f77d47e32160b2388770877", "expected_flow": "cancel_succeeded",
        "business_time": "2018-05-02T10:00:00-03:00",
        "modified_fields": ["order_status"], "order_override": {"order_status": "canceled"},
        "order_amount_centavos": 16400,
    },
    {
        "scenario_id": "SCEN-SUCC-02", "category": "succeeded",
        "scenario_name": "Hoàn tiền giao trễ 7 ngày mô phỏng thành công sau duyệt",
        "description": "Người duyệt đồng ý đề nghị, hệ thống thực thi hoàn tiền và ghi sổ",
        "base_order_id": "0020a67265a7e6d0bb14d59a721ee316", "expected_flow": "refund_executed_succeeded",
        "business_time": "2018-05-18T12:00:00-03:00",
        "modified_fields": ["simulated_execution_status"], "order_override": {},
        "order_amount_centavos": 23000,
    },
    {
        "scenario_id": "SCEN-SUCC-03", "category": "succeeded",
        "scenario_name": "Hoàn tiền đơn đã hủy mô phỏng thành công sau duyệt",
        "description": "Đơn canceled được duyệt và giải ngân hoàn tiền thành công",
        "base_order_id": "0021b30f6e77a47e32160b2388770888", "expected_flow": "refund_executed_succeeded",
        "business_time": "2018-05-18T12:00:00-03:00",
        "modified_fields": ["simulated_execution_status"], "order_override": {},
        "order_amount_centavos": 14200,
    },
    {
        "scenario_id": "SCEN-SUCC-04", "category": "succeeded",
        "scenario_name": "Tạo ca hỗ trợ giao trễ thành công và tiếp nhận",
        "description": "Hồ sơ hỗ trợ giao trễ được tạo và nhân viên tiếp nhận xử lý",
        "base_order_id": "0022c41f7e88b58f43271c3499881999", "expected_flow": "late_delivery_case_created",
        "business_time": "2018-05-12T12:00:00-03:00",
        "modified_fields": ["support_case_created"], "order_override": {},
        "order_amount_centavos": 19500,
    },
    {
        "scenario_id": "SCEN-SUCC-05", "category": "succeeded",
        "scenario_name": "Tạo ca khiếu nại hàng lỗi thành công kèm bằng chứng",
        "description": "Khách gửi hình ảnh hàng lỗi, ca được gắn mã truy vết và lưu trữ",
        "base_order_id": "0023d52f8f99c69f54382d4500992000", "expected_flow": "verification_case_created",
        "business_time": "2018-05-12T12:00:00-03:00",
        "modified_fields": ["support_case_created"], "order_override": {},
        "order_amount_centavos": 31000,
    },
    {
        "scenario_id": "SCEN-SUCC-06", "category": "succeeded",
        "scenario_name": "Gửi lại yêu cầu hoàn tiền đã thành công trả về kết quả cũ",
        "description": "Chống trùng lặp: gọi lại cùng yêu cầu trả về trạng thái simulated_succeeded",
        "base_order_id": "0024e63f9f00d70f65493e5611003111", "expected_flow": "idempotent_replay_success",
        "business_time": "2018-05-18T12:00:00-03:00",
        "modified_fields": ["idempotency_replay"], "order_override": {},
        "order_amount_centavos": 17500,
    },
]

# 12 hồ sơ duyệt mẫu
SAMPLE_APPROVALS_RAW = [
    {
        "case_id": "APP-CASE-01", "order_id": "ord_app_01", "action_type": "refund",
        "amount_centavos": 14930, "status": "pending_approval", "version": 1,
        "reason": "Giao trễ quá 7 ngày theo POL-04",
        "approver_id": None, "decision": None, "decision_reason": None,
    },
    {
        "case_id": "APP-CASE-02", "order_id": "ord_app_02", "action_type": "refund",
        "amount_centavos": 3584, "status": "pending_approval", "version": 1,
        "reason": "Hoàn tiền đơn đã hủy theo POL-07",
        "approver_id": None, "decision": None, "decision_reason": None,
    },
    {
        "case_id": "APP-CASE-03", "order_id": "ord_app_03", "action_type": "refund",
        "amount_centavos": 28456, "status": "pending_approval", "version": 1,
        "reason": "Giao trễ 10 ngày đơn giá trị cao",
        "approver_id": None, "decision": None, "decision_reason": None,
    },
    {
        "case_id": "APP-CASE-04", "order_id": "ord_app_04", "action_type": "refund",
        "amount_centavos": 23000, "status": "approved", "version": 1,
        "reason": "Giao trễ 8 ngày; bưu cục không cập nhật thông tin",
        "approver_id": "approver_1", "decision": "approved", "decision_reason": "Đủ điều kiện hoàn theo chính sách",
    },
    {
        "case_id": "APP-CASE-05", "order_id": "ord_app_05", "action_type": "refund",
        "amount_centavos": 14200, "status": "executed", "version": 1,
        "reason": "Đơn đã hủy; hoàn tiền mô phỏng thành công",
        "approver_id": "approver_1", "decision": "approved", "decision_reason": "Đã đối chiếu thanh toán thành công",
    },
    {
        "case_id": "APP-CASE-06", "order_id": "ord_app_06", "action_type": "cancel",
        "amount_centavos": 16400, "status": "executed", "version": 1,
        "reason": "Hủy đơn trước vận chuyển và hoàn tiền tức thì",
        "approver_id": "approver_1", "decision": "approved", "decision_reason": "Chưa xuất kho người bán",
    },
    {
        "case_id": "APP-CASE-07", "order_id": "ord_app_07", "action_type": "refund",
        "amount_centavos": 18200, "status": "rejected", "version": 1,
        "reason": "Khách báo giao trễ nhưng bưu cục xác nhận đã giao sáng nay",
        "approver_id": "approver_1", "decision": "rejected", "decision_reason": "Bưu cục xác nhận giao hàng thành công",
    },
    {
        "case_id": "APP-CASE-08", "order_id": "ord_app_08", "action_type": "refund",
        "amount_centavos": 9500, "status": "rejected", "version": 1,
        "reason": "Nghi vấn tài khoản lạm dụng chính sách hoàn",
        "approver_id": "approver_1", "decision": "rejected", "decision_reason": "Tài khoản có dấu hiệu vi phạm điều khoản",
    },
    {
        "case_id": "APP-CASE-09", "order_id": "ord_app_09", "action_type": "cancel",
        "amount_centavos": 7800, "status": "rejected", "version": 1,
        "reason": "Kiện hàng đã đưa vào dây chuyền phân loại bưu cục",
        "approver_id": "approver_1", "decision": "rejected", "decision_reason": "Không thể dừng kiện hàng trên băng chuyền",
    },
    {
        "case_id": "APP-CASE-10", "order_id": "ord_app_10", "action_type": "refund",
        "amount_centavos": 19800, "status": "expired", "version": 1,
        "reason": "Quá 24 giờ chưa được xử lý bởi người duyệt",
        "approver_id": None, "decision": None, "decision_reason": "Tự động hết hạn sau 24h",
    },
    {
        "case_id": "APP-CASE-11", "order_id": "ord_app_11", "action_type": "refund",
        "amount_centavos": 14500, "status": "expired", "version": 1,
        "reason": "Khách không xác nhận trong vòng 15 phút",
        "approver_id": None, "decision": None, "decision_reason": "Mã xác nhận hết hạn",
    },
    {
        "case_id": "APP-CASE-12", "order_id": "ord_app_12", "action_type": "refund",
        "amount_centavos": 21000, "status": "conflict", "version": 1,
        "reason": "Xung đột phiên bản khi hai người duyệt cùng thao tác",
        "approver_id": "approver_1", "decision": "conflict", "decision_reason": "Phiên bản đề nghị đã bị thay đổi",
    },
]


def generate_fixtures():
    DEMO_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Định dạng tình huống
    scenarios = []
    for sc in SCENARIOS_RAW:
        entry = {
            "scenario_id": sc["scenario_id"],
            "category": sc["category"],
            "scenario_name": sc["scenario_name"],
            "description": sc["description"],
            "source_type": "synthetic",
            "generator_version": GENERATOR_VERSION,
            "generator_seed": GENERATOR_SEED,
            "base_order_id": sc["base_order_id"],
            "business_time": sc["business_time"],
            "modified_fields": sc["modified_fields"],
            "expected_flow": sc["expected_flow"],
            "order_amount_centavos": sc.get("order_amount_centavos", 10000),
            "money_matched": sc.get("money_matched", True),
            "dispute_type": sc.get("dispute_type"),
            "rejection_reason": sc.get("rejection_reason"),
        }
        scenarios.append(entry)

    with SCENARIOS_JSON_PATH.open("w", encoding="utf-8") as f:
        json.dump({"total_scenarios": len(scenarios), "generator_version": GENERATOR_VERSION, "scenarios": scenarios}, f, indent=2, ensure_ascii=False)

    # 2. Định dạng hồ sơ duyệt mẫu
    with APPROVALS_JSON_PATH.open("w", encoding="utf-8") as f:
        json.dump({"total_sample_approvals": len(SAMPLE_APPROVALS_RAW), "sample_approvals": SAMPLE_APPROVALS_RAW}, f, indent=2, ensure_ascii=False)

    # 3. Nạp vào cơ sở dữ liệu order_care_demo.db
    conn = sqlite3.connect(str(DEMO_DB_PATH))
    init_demo_schema(conn)
    cursor = conn.cursor()

    now_utc = datetime.now(timezone.utc).isoformat()
    for sc in scenarios:
        cursor.execute(
            """INSERT OR REPLACE INTO scenarios 
               (scenario_id, scenario_name, description, source_type, generator_version, 
                generator_seed, base_order_id, business_time, modified_fields_json, expected_flow, created_at_utc)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                sc["scenario_id"], sc["scenario_name"], sc["description"],
                sc["source_type"], sc["generator_version"], sc["generator_seed"],
                sc["base_order_id"], sc["business_time"], json.dumps(sc["modified_fields"]),
                sc["expected_flow"], now_utc
            )
        )

    for app in SAMPLE_APPROVALS_RAW:
        req_id = f"req_{app['case_id'].lower()}"
        cursor.execute(
            """INSERT OR REPLACE INTO action_requests
               (request_id, order_id, principal_id, action_type, amount_centavos, reason,
                policy_clause_id, status, version, created_at_utc, updated_at_utc)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                req_id, app["order_id"], "princ_cust_01", app["action_type"],
                app["amount_centavos"], app["reason"], "REF-01",
                app["status"], app["version"], now_utc, now_utc
            )
        )
        if app["decision"] is not None:
            cursor.execute(
                """INSERT OR REPLACE INTO approval_decisions
                   (decision_id, request_id, request_version, approver_id, decision, reason, decided_at_utc)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    f"dec_{app['case_id'].lower()}", req_id, app["version"],
                    app["approver_id"] or "system", app["decision"], app["decision_reason"] or "",
                    now_utc
                )
            )

    conn.commit()
    conn.close()

    return {
        "scenarios_count": len(scenarios),
        "approvals_count": len(SAMPLE_APPROVALS_RAW),
        "categories_covered": list({s["category"] for s in scenarios}),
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
