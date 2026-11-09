"""Động cơ thực thi quy tắc DEMO-1 — M0-11 & M1-05.

Đánh giá điều kiện trên dữ liệu M0/M1 theo PRD; không thực thi hành động.
"""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from order_care.core.time_context import (
    overdue_days,
    parse_datetime_flexible,
)

ROOT = Path(__file__).resolve().parents[2]
RULES_JSON_PATH = ROOT / "data" / "rules" / "demo1_rules.json"


@dataclass
class ActionEligibilityResult:
    status: str  # 'eligible', 'ineligible', 'needs_review', 'access_denied', 'conflict'
    rule_id: str
    action_type: str  # 'cancel', 'refund', 'late_delivery_case', 'support_case'
    amount_centavos: int
    requires_approval: bool
    reason_code: str
    message: str
    policy_clause_id: str


class Demo1Engine:
    def __init__(self, rules_path: Path = RULES_JSON_PATH):
        with rules_path.open(encoding="utf-8") as f:
            self.spec = json.load(f)
        self.rules_by_id = {r["rule_id"]: r for r in self.spec["rules"]}

    def check_access(self, requester_customer_id: str, order_customer_id: str) -> bool:
        """POL-01: Kiểm tra quyền sở hữu đơn."""
        return requester_customer_id == order_customer_id

    def evaluate_action_eligibility(
        self,
        order: dict[str, Any],
        action_type: str,  # 'cancel' hoặc 'refund'
        business_time: datetime,
        requester_customer_id: str | None = None,
        dispute_type: str | None = None,
        has_active_request: bool = False,
        total_refunded_centavos: int = 0,
        money_matched: bool = True,
    ) -> ActionEligibilityResult:
        """Đánh giá điều kiện thực hiện hành động dựa trên POL-01 đến POL-11."""
        order_customer_id = order.get("customer_id")

        # POL-01: Quyền truy cập
        if (
            requester_customer_id is not None
            and requester_customer_id != order_customer_id
        ):
            return ActionEligibilityResult(
                status="access_denied",
                rule_id="POL-01",
                action_type=action_type,
                amount_centavos=0,
                requires_approval=False,
                reason_code="ERR_ACCESS_DENIED",
                message="Bạn không có quyền truy cập đơn hàng này.",
                policy_clause_id="ACC-01",
            )

        # POL-10: Đang có yêu cầu nhạy cảm hoạt động
        if has_active_request:
            return ActionEligibilityResult(
                status="conflict",
                rule_id="POL-10",
                action_type=action_type,
                amount_centavos=0,
                requires_approval=False,
                reason_code="ERR_ACTIVE_REQUEST_EXISTS",
                message="Đơn hàng đang có một yêu cầu đang hoạt động, không thể tạo thêm.",
                policy_clause_id="APP-02",
            )

        # POL-11: Đã hoàn tiền toàn đơn trước đó
        paid_amount = order.get("paid_total_centavos")
        valid_amount = type(paid_amount) is int and paid_amount >= 0
        if valid_amount and total_refunded_centavos >= paid_amount and paid_amount > 0:
            return ActionEligibilityResult(
                status="ineligible",
                rule_id="POL-11",
                action_type=action_type,
                amount_centavos=0,
                requires_approval=False,
                reason_code="ERR_ALREADY_REFUNDED",
                message="Đơn hàng đã được hoàn tiền đầy đủ trước đó.",
                policy_clause_id="REF-04",
            )

        # POL-09: Dữ liệu bất thường, thiếu dòng hàng hoặc sai lệch tiền
        status = order.get("order_status")
        if (
            not valid_amount
            or not money_matched
            or not order.get("money_matched", True)
            or order.get("items_count") == 0
            or order.get("payments_count") == 0
            or status
            not in {
                "created",
                "approved",
                "invoiced",
                "processing",
                "shipped",
                "delivered",
                "canceled",
            }
        ):
            return ActionEligibilityResult(
                status="needs_review",
                rule_id="POL-09",
                action_type=action_type,
                amount_centavos=0,
                requires_approval=True,
                reason_code="ERR_NEEDS_REVIEW_DATA_ANOMALY",
                message="Dữ liệu đơn hàng có bất thường hoặc tiền chưa khớp; cần chuyển nhân viên kiểm tra.",
                policy_clause_id="COMP-02",
            )

        # POL-08: Khách khiếu nại chưa nhận được hàng
        if dispute_type == "delivered_not_received":
            return ActionEligibilityResult(
                status="needs_review",
                rule_id="POL-08",
                action_type="support_case",
                amount_centavos=0,
                requires_approval=True,
                reason_code="ERR_DISPUTE_DELIVERED_NOT_RECEIVED",
                message="Khách khiếu nại chưa nhận được dù hệ thống báo đã giao; cần hỗ trợ viên kiểm tra.",
                policy_clause_id="COMP-01",
            )

        # Khách khiếu nại hàng lỗi hỏng hoặc thiếu phụ kiện
        if dispute_type in ("defective_item", "missing_item"):
            return ActionEligibilityResult(
                status="needs_review",
                rule_id="POL-08",
                action_type="support_case",
                amount_centavos=0,
                requires_approval=True,
                reason_code="ERR_DISPUTE_ITEM_ISSUE",
                message="Khách khiếu nại sản phẩm lỗi hoặc thiếu hàng; cần chuyển hỗ trợ viên xử lý.",
                policy_clause_id="COMP-01",
            )

        carrier_date = parse_datetime_flexible(
            order.get("order_delivered_carrier_date")
        )
        delivered_date = parse_datetime_flexible(
            order.get("order_delivered_customer_date")
        )
        est_date = parse_datetime_flexible(order.get("order_estimated_delivery_date"))

        # LUỒNG HỦY ĐƠN (CANCEL)
        if action_type == "cancel":
            # POL-06: Đã giao sang vận chuyển
            if carrier_date is not None or status in ("shipped", "delivered"):
                return ActionEligibilityResult(
                    status="ineligible",
                    rule_id="POL-06",
                    action_type="cancel",
                    amount_centavos=0,
                    requires_approval=False,
                    reason_code="ERR_CANNOT_CANCEL_HANDED_TO_CARRIER",
                    message="Đơn hàng đã bàn giao cho bên vận chuyển, không thể hủy tự phục vụ.",
                    policy_clause_id="CANC-02",
                )

            # POL-05: Đơn chưa bàn giao vận chuyển
            if status in ("created", "approved", "invoiced", "processing") and carrier_date is None:
                return ActionEligibilityResult(
                    status="eligible",
                    rule_id="POL-05",
                    action_type="cancel",
                    amount_centavos=paid_amount,
                    requires_approval=True,
                    reason_code="OK_CANCEL_ELIGIBLE",
                    message="Đơn hàng đủ điều kiện gửi đề nghị hủy tự phục vụ.",
                    policy_clause_id="CANC-01",
                )

            return ActionEligibilityResult(
                status="ineligible",
                rule_id="POL-09",
                action_type="cancel",
                amount_centavos=0,
                requires_approval=False,
                reason_code="ERR_STATUS_NOT_CANCELLABLE",
                message="Trạng thái hiện tại của đơn hàng không hỗ trợ hủy.",
                policy_clause_id="CANC-02",
            )

        # LUỒNG HOÀN TIỀN (REFUND)
        if action_type == "refund":
            # POL-07: Đơn đã hủy và có thanh toán hợp lệ
            if status == "canceled":
                return ActionEligibilityResult(
                    status="eligible",
                    rule_id="POL-07",
                    action_type="refund",
                    amount_centavos=paid_amount,
                    requires_approval=True,
                    reason_code="OK_REFUND_CANCELED_ORDER",
                    message="Đơn đã hủy đủ điều kiện gửi đề nghị hoàn tiền toàn đơn (cần duyệt).",
                    policy_clause_id="REF-02",
                )

            # POL-02: Đơn đã giao chuẩn, không tranh chấp
            if delivered_date is not None or status == "delivered":
                return ActionEligibilityResult(
                    status="ineligible",
                    rule_id="POL-02",
                    action_type="refund",
                    amount_centavos=0,
                    requires_approval=False,
                    reason_code="ERR_DELIVERED_NO_AUTOMATIC_REFUND",
                    message="Đơn hàng đã được giao thành công; giao trễ trong quá khứ không tự tạo quyền hoàn tiền.",
                    policy_clause_id="REF-03",
                )

            # Đơn chưa giao: kiểm tra ranh giới giao trễ
            if est_date is not None:
                days_late = overdue_days(est_date, business_time)
                # POL-04: Trễ ít nhất 7 ngày và đã thanh toán đủ
                if days_late >= 7:
                    return ActionEligibilityResult(
                        status="eligible",
                        rule_id="POL-04",
                        action_type="refund",
                        amount_centavos=paid_amount,
                        requires_approval=True,
                        reason_code="OK_REFUND_OVERDUE_7_DAYS",
                        message="Đơn hàng giao trễ từ 7 ngày trở lên đủ điều kiện đề nghị hoàn tiền toàn đơn (cần duyệt).",
                        policy_clause_id="REF-01",
                    )
                elif days_late > 0:
                    # POL-03: Trễ dưới 7 ngày -> Chỉ được tạo ca hỗ trợ giao trễ, không được hoàn tiền
                    return ActionEligibilityResult(
                        status="ineligible",
                        rule_id="POL-03",
                        action_type="refund",
                        amount_centavos=0,
                        requires_approval=False,
                        reason_code="ERR_LATE_UNDER_7_DAYS_SUPPORT_CASE_ONLY",
                        message="Đơn trễ dưới 7 ngày chỉ được tạo hồ sơ theo dõi giao trễ, chưa đủ điều kiện hoàn tiền.",
                        policy_clause_id="SHIP-02",
                    )
                else:
                    return ActionEligibilityResult(
                        status="ineligible",
                        rule_id="POL-02",
                        action_type="refund",
                        amount_centavos=0,
                        requires_approval=False,
                        reason_code="ERR_NOT_OVERDUE",
                        message="Đơn hàng chưa quá hạn giao dự kiến.",
                        policy_clause_id="SHIP-01",
                    )

            return ActionEligibilityResult(
                status="needs_review",
                rule_id="POL-09",
                action_type="refund",
                amount_centavos=0,
                requires_approval=True,
                reason_code="ERR_MISSING_ESTIMATED_DATE",
                message="Thiếu ngày giao dự kiến để xét hoàn tiền.",
                policy_clause_id="COMP-02",
            )

        raise ValueError(f"Loại hành động không hỗ trợ: {action_type}")
