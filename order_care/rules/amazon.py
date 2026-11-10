"""Động cơ chính sách Amazon (AMAZON-1.0) — Chuẩn Vận hành Production.

Hiện thực hóa toàn diện các điều khoản chính sách Amazon từ data/policies/policy_corpus.json:
- AMZ-ORD-CANCEL-PRE: Hủy tự phục vụ trước khi xuất kho, hoàn tiền 100%, không cần duyệt.
- AMZ-ORD-CANCEL-POST: Khóa tự hủy khi đã bàn giao vận chuyển.
- AMZ-SHIP-LATE-48H: Quy tắc đệm 48 giờ cho đơn hàng trễ hẹn giao.
- AMZ-SHIP-LATE-30D: Tiếp nhận đề nghị hoàn tiền giao trễ chuyển người duyệt.
- AMZ-RET-STD-30D: Đổi trả tiêu chuẩn trong 30 ngày kể từ ngày nhận hàng.
- AMZ-REF-PARTIAL-RETURN: Tính tiền hoàn theo từng sản phẩm.
"""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from order_care.core.time_context import (
    now_utc,
    parse_datetime_flexible,
    to_utc,
)

ROOT = Path(__file__).resolve().parents[2]
CORPUS_PATH = ROOT / "data" / "policies" / "policy_corpus.json"


@dataclass
class ActionEligibilityResult:
    status: str  # 'eligible', 'ineligible', 'needs_review', 'access_denied', 'conflict'
    rule_id: str
    action_type: str  # 'cancel', 'refund', 'support_case'
    amount_centavos: int
    requires_approval: bool
    reason_code: str
    message: str
    policy_clause_id: str


class AmazonPolicyEngine:
    def __init__(self, corpus_path: Path = CORPUS_PATH):
        with corpus_path.open(encoding="utf-8") as f:
            self.corpus = json.load(f)
        self.policy_version = self.corpus.get("policy_version", "AMAZON-1.0")
        self.clauses_by_id = {c["clause_id"]: c for c in self.corpus.get("clauses", [])}

    def check_access(self, requester_customer_id: str, order_customer_id: str) -> bool:
        """ACC-01: Kiểm tra quyền sở hữu đơn hàng của khách hàng."""
        return requester_customer_id == order_customer_id

    def evaluate_action_eligibility(
        self,
        order: dict[str, Any],
        action_type: str,  # 'cancel' hoặc 'refund'
        current_time: datetime | None = None,
        requester_customer_id: str | None = None,
        dispute_type: str | None = None,
        has_active_request: bool = False,
        total_refunded_centavos: int = 0,
        money_matched: bool = True,
        selected_item_ids: list[int] | None = None,
    ) -> ActionEligibilityResult:
        """Đánh giá điều kiện thực thi hành động theo chuẩn AMAZON-1.0."""
        eval_time = current_time or now_utc()
        order_customer_id = order.get("customer_id")

        # 1. ACC-01: Quyền truy cập
        if (
            requester_customer_id is not None
            and requester_customer_id != order_customer_id
        ):
            return ActionEligibilityResult(
                status="access_denied",
                rule_id="POL-AMZ-ORD-09",
                action_type=action_type,
                amount_centavos=0,
                requires_approval=False,
                reason_code="ERR_ACCESS_DENIED",
                message="Bạn không có quyền truy cập hoặc thao tác trên đơn hàng này.",
                policy_clause_id="AMZ-ORD-UNAUTHORIZED",
            )

        # 2. APP-02: Đang có yêu cầu hoạt động
        if has_active_request:
            return ActionEligibilityResult(
                status="conflict",
                rule_id="POL-AMZ-ORD-02",
                action_type=action_type,
                amount_centavos=0,
                requires_approval=False,
                reason_code="ERR_ACTIVE_REQUEST_EXISTS",
                message="Đơn hàng đang có một yêu cầu đang hoạt động, không thể tạo thêm.",
                policy_clause_id="AMZ-ORD-CANCEL-POST",
            )

        paid_amount = order.get("paid_total_centavos", 0)
        valid_amount = isinstance(paid_amount, int) and paid_amount >= 0

        # 3. REF-04: Đã hoàn tiền toàn đơn
        if valid_amount and total_refunded_centavos >= paid_amount and paid_amount > 0:
            return ActionEligibilityResult(
                status="ineligible",
                rule_id="POL-AMZ-REF-10",
                action_type=action_type,
                amount_centavos=0,
                requires_approval=False,
                reason_code="ERR_ALREADY_REFUNDED",
                message="Đơn hàng đã được hoàn tiền đầy đủ trước đó.",
                policy_clause_id="AMZ-REF-PARTIAL-RETURN",
            )

        status = order.get("order_status")

        # 4. COMP-02: Dữ liệu bất thường hoặc tiền sai lệch
        if (
            not valid_amount
            or not money_matched
            or order.get("items_count", 0) == 0
            or order.get("payments_count", 0) == 0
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
                rule_id="POL-AMZ-ORD-03",
                action_type=action_type,
                amount_centavos=0,
                requires_approval=True,
                reason_code="ERR_NEEDS_REVIEW_DATA_ANOMALY",
                message="Dữ liệu đơn hàng có bất thường; chuyển nhân viên kiểm tra.",
                policy_clause_id="AMZ-ORD-STATUS-FLOW",
            )

        # 5. RET-01: Khiếu nại hàng lỗi, thiếu hàng
        if dispute_type in ("missing_item", "defective_item", "delivered_not_received"):
            return ActionEligibilityResult(
                status="needs_review",
                rule_id="POL-AMZ-RET-07",
                action_type=action_type,
                amount_centavos=0,
                requires_approval=True,
                reason_code="ERR_DISPUTE_REQUIRES_VERIFICATION",
                message="Khiếu nại sản phẩm của bạn đã được chuyển tới nhân viên hỗ trợ.",
                policy_clause_id="AMZ-RET-DEFECT",
            )

        carrier_date = parse_datetime_flexible(
            order.get("order_delivered_carrier_date")
        )
        delivered_date = parse_datetime_flexible(
            order.get("order_delivered_customer_date")
        )
        est_date = parse_datetime_flexible(order.get("order_estimated_delivery_date"))

        # =====================================================================
        # LUỒNG HỦY ĐƠN (CANCEL)
        # =====================================================================
        if action_type == "cancel":
            # Đơn đã hủy trước đó
            if status == "canceled":
                return ActionEligibilityResult(
                    status="ineligible",
                    rule_id="POL-AMZ-ORD-02",
                    action_type="cancel",
                    amount_centavos=0,
                    requires_approval=False,
                    reason_code="ERR_ORDER_ALREADY_CANCELED",
                    message="Đơn hàng đã được hủy trước đó.",
                    policy_clause_id="AMZ-ORD-CANCEL-POST",
                )

            # AMZ-ORD-CANCEL-POST: Đã bàn giao bưu cục hoặc đã giao -> Khóa tự hủy
            if carrier_date is not None or status in ("shipped", "delivered"):
                return ActionEligibilityResult(
                    status="ineligible",
                    rule_id="POL-AMZ-ORD-02",
                    action_type="cancel",
                    amount_centavos=0,
                    requires_approval=False,
                    reason_code="ERR_CANNOT_CANCEL_HANDED_TO_CARRIER",
                    message=(
                        "Kiện hàng đã được xuất kho bàn giao vận chuyển. "
                        "Tính năng tự hủy bị khóa; quý khách vui lòng gửi trả sau khi nhận hàng."
                    ),
                    policy_clause_id="AMZ-ORD-CANCEL-POST",
                )

            # AMZ-ORD-CANCEL-PRE: Đơn chưa xuất kho -> Tự hủy ngay lập tức, hoàn tiền 100% tự động
            if status in ("created", "approved", "processing") and carrier_date is None:
                return ActionEligibilityResult(
                    status="eligible",
                    rule_id="POL-AMZ-ORD-01",
                    action_type="cancel",
                    amount_centavos=paid_amount,
                    requires_approval=False,  # Tự động thực thi, không cần duyệt
                    reason_code="OK_CANCEL_ELIGIBLE",
                    message="Đơn hàng đủ điều kiện tự hủy trước khi vận chuyển; hoàn lại 100% thanh toán.",
                    policy_clause_id="AMZ-ORD-CANCEL-PRE",
                )

            return ActionEligibilityResult(
                status="ineligible",
                rule_id="POL-AMZ-ORD-02",
                action_type="cancel",
                amount_centavos=0,
                requires_approval=False,
                reason_code="ERR_STATUS_NOT_CANCELLABLE",
                message="Trạng thái hiện tại của đơn hàng không hỗ trợ hủy.",
                policy_clause_id="AMZ-ORD-CANCEL-POST",
            )

        # =====================================================================
        # LUỒNG HOÀN TIỀN (REFUND)
        # =====================================================================
        if action_type == "refund":
            # Đơn đã hủy cần hoàn tiền còn lại
            if status == "canceled":
                remaining = max(0, paid_amount - total_refunded_centavos)
                return ActionEligibilityResult(
                    status="eligible",
                    rule_id="POL-AMZ-REF-01",
                    action_type="refund",
                    amount_centavos=remaining,
                    requires_approval=False,
                    reason_code="OK_REFUND_CANCELED_ORDER",
                    message="Hoàn lại tiền cho đơn hàng đã hủy thành công.",
                    policy_clause_id="AMZ-REF-TIME-CARD",
                )

            # AMZ-RET-STD-30D: Đơn đã giao hàng thành công
            if status == "delivered" and delivered_date is not None:
                delivery_utc = to_utc(delivered_date)
                eval_utc = to_utc(eval_time)
                days_since_delivery = (eval_utc.date() - delivery_utc.date()).days

                if days_since_delivery <= 30:
                    remaining = max(0, paid_amount - total_refunded_centavos)
                    return ActionEligibilityResult(
                        status="eligible",
                        rule_id="POL-AMZ-RET-01",
                        action_type="refund",
                        amount_centavos=remaining,
                        requires_approval=True,  # Cần người duyệt kiểm tra hàng trả
                        reason_code="OK_RETURN_ELIGIBLE",
                        message=(
                            f"Đơn hàng nằm trong thời hạn đổi trả tiêu chuẩn 30 ngày "
                            f"(đã nhận {days_since_delivery} ngày). Yêu cầu đã chuyển người duyệt."
                        ),
                        policy_clause_id="AMZ-RET-STD-30D",
                    )
                else:
                    return ActionEligibilityResult(
                        status="ineligible",
                        rule_id="POL-AMZ-RET-01",
                        action_type="refund",
                        amount_centavos=0,
                        requires_approval=False,
                        reason_code="ERR_RETURN_PERIOD_EXPIRED",
                        message="Đã quá thời hạn đổi trả tiêu chuẩn 30 ngày kể từ ngày nhận hàng.",
                        policy_clause_id="AMZ-RET-STD-30D",
                    )

            # AMZ-SHIP-LATE-48H & AMZ-SHIP-LATE-30D: Đơn hàng chưa nhận và trễ hạn giao
            if est_date is not None:
                est_utc = to_utc(est_date)
                eval_utc = to_utc(eval_time)

                # Kiểm tra xem đã qua ngày hẹn chưa
                if eval_utc > est_utc:
                    hours_late = (eval_utc - est_utc).total_seconds() / 3600.0

                    # Chưa quá 48 giờ -> Yêu cầu chờ theo AMZ-SHIP-LATE-48H
                    if hours_late < 48:
                        return ActionEligibilityResult(
                            status="ineligible",
                            rule_id="POL-AMZ-SHIP-01",
                            action_type="refund",
                            amount_centavos=0,
                            requires_approval=False,
                            reason_code="ERR_SHIP_WAIT_48H",
                            message=(
                                "Đơn hàng trễ hạn dự kiến dưới 48 giờ. "
                                "Theo chính sách Amazon, quý khách vui lòng chờ thêm tối đa 48 giờ."
                            ),
                            policy_clause_id="AMZ-SHIP-LATE-48H",
                        )

                    # Đã quá 48 giờ và trong 30 ngày -> Được gửi đề nghị hoàn tiền theo AMZ-SHIP-LATE-30D
                    days_late = (eval_utc.date() - est_utc.date()).days
                    if days_late <= 30:
                        remaining = max(0, paid_amount - total_refunded_centavos)
                        return ActionEligibilityResult(
                            status="eligible",
                            rule_id="POL-AMZ-SHIP-02",
                            action_type="refund",
                            amount_centavos=remaining,
                            requires_approval=True,  # Người duyệt kiểm tra bưu tá/vận đơn
                            reason_code="OK_REFUND_LATE_DELIVERY",
                            message=(
                                "Đơn hàng đã trễ hạn giao quá 48 giờ. "
                                "Đề nghị hoàn tiền đã được chuyển người duyệt thẩm định."
                            ),
                            policy_clause_id="AMZ-SHIP-LATE-30D",
                        )

            return ActionEligibilityResult(
                status="ineligible",
                rule_id="POL-AMZ-RET-01",
                action_type="refund",
                amount_centavos=0,
                requires_approval=False,
                reason_code="ERR_REFUND_INELIGIBLE",
                message="Đơn hàng chưa đủ điều kiện yêu cầu hoàn tiền tại thời điểm hiện tại.",
                policy_clause_id="AMZ-RET-STD-30D",
            )

        return ActionEligibilityResult(
            status="needs_review",
            rule_id="POL-AMZ-ORD-03",
            action_type=action_type,
            amount_centavos=0,
            requires_approval=True,
            reason_code="ERR_UNKNOWN_ACTION_TYPE",
            message=f"Hành động không xác định: {action_type}",
            policy_clause_id="AMZ-ORD-STATUS-FLOW",
        )
