"""Dịch vụ đánh giá điều kiện thực thi hành động (EligibilityService) — Chuẩn AMAZON-1.0 Production.

Đánh giá điều kiện hủy đơn, hoàn tiền, đổi trả theo chính sách Amazon thời gian thực:
- AMZ-ORD-CANCEL-PRE: Hủy đơn tự phục vụ trước xuất kho (100% tự động, hoàn tiền ngay, requires_approval=False).
- AMZ-ORD-CANCEL-POST: Khóa tự hủy khi đã bàn giao bên vận chuyển.
- AMZ-SHIP-LATE-48H / AMZ-SHIP-LATE-30D: Xử lý giao trễ qua bộ đệm 48h và gửi phê duyệt.
- AMZ-RET-STD-30D: Đổi trả tiêu chuẩn trong 30 ngày kể từ ngày nhận hàng.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.core.time_context import now_utc
from order_care.db.models import (
    ActionRequest,
    Principal,
    SimulatedExecution,
)
from order_care.eligibility.schemas import (
    EligibilityInput,
    EligibilityOutput,
    EligibilityStatus,
)
from order_care.orders.schemas import OrderOutput
from order_care.orders.service import (
    OrderContextError,
    OrderService,
)
from order_care.rules.amazon import AmazonPolicyEngine

LEGACY_TO_AMAZON_CLAUSE_MAP: dict[str, str] = {
    "ACC-01": "AMZ-ORD-UNAUTHORIZED",
    "ACC-02": "AMZ-ORD-COMMUNICATION",
    "STAT-01": "AMZ-ORD-STATUS-FLOW",
    "STAT-02": "AMZ-ORD-STATUS-FLOW",
    "SHIP-01": "AMZ-SHIP-GUARANTEE",
    "SHIP-02": "AMZ-SHIP-LATE-48H",
    "CANC-01": "AMZ-ORD-CANCEL-PRE",
    "CANC-02": "AMZ-ORD-CANCEL-POST",
    "REF-01": "AMZ-SHIP-LATE-30D",
    "REF-02": "AMZ-REF-TIME-CARD",
    "REF-03": "AMZ-RET-STD-30D",
    "REF-04": "AMZ-REF-PARTIAL-RETURN",
    "RET-01": "AMZ-RET-DEFECT",
    "RET-02": "AMZ-RET-FREE-DROP",
    "APP-01": "AMZ-MKT-ATOZ-TIMELINE",
    "APP-02": "AMZ-ORD-CANCEL-POST",
    "APP-03": "AMZ-MKT-ATOZ-COVER",
    "COMP-01": "AMZ-MKT-ATOZ-COVER",
    "COMP-02": "AMZ-ORD-STATUS-FLOW",
}


class EligibilityService:
    def __init__(self):
        self.engine = AmazonPolicyEngine()
        self.orders = OrderService()
        self.version = self.engine.policy_version
        self.clauses = self.engine.clauses_by_id

    async def check_action_eligibility(
        self,
        session: AsyncSession,
        principal: Principal,
        order_id: str,
        payload: EligibilityInput,
    ) -> EligibilityOutput:
        view: OrderOutput | None = None
        existing_request_id: str | None = None

        def result(
            status: EligibilityStatus,
            reason: str,
            message: str,
            rule_id: str = "POL-AMZ-ORD-01",
            clause_id: str = "AMZ-ORD-CANCEL-PRE",
            amount: int = 0,
            requires_approval: bool = False,
        ) -> EligibilityOutput:
            effective_clause_id = LEGACY_TO_AMAZON_CLAUSE_MAP.get(clause_id, clause_id)
            clause = self.clauses.get(effective_clause_id)
            clause_ids = [effective_clause_id] if clause is not None else []

            if clause is None:
                status = "needs_review"
                reason = "ERR_POLICY_CLAUSE_MISSING"
                message = "Thiếu điều khoản đúng phiên bản; cần nhân viên kiểm tra."
                amount = 0
                requires_approval = False

            return EligibilityOutput(
                order_id=order_id,
                action_type=payload.action_type,
                status=status,
                amount_centavos=(amount if status == "eligible" else 0),
                requires_approval=(status == "eligible" and requires_approval),
                requires_human_review=(status == "needs_review"),
                reason_codes=[reason],
                rule_id=rule_id,
                message=message,
                policy_clause_ids=clause_ids,
                policy_version=self.version,
                dataset_release_id=(view.dataset_release_id if view else None),
                scenario_id=(view.scenario_id if view else None),
                business_time=(view.business_time if view else now_utc()),
                existing_request_id=existing_request_id,
                data_issues=(view.issues if view else []),
            )

        try:
            view = await self.orders.get_order(
                session,
                principal,
                order_id,
            )
        except OrderContextError:
            return result(
                "needs_review",
                "ERR_INVALID_ORDER_CONTEXT",
                "Ngữ cảnh đơn hàng không hợp lệ; cần nhân viên kiểm tra.",
                requires_approval=False,
            )

        paid = view.money.paid_total_centavos

        required_fields = {
            "order_purchase_timestamp",
            "order_estimated_delivery_date",
            "order_status",
            "items",
            "payments",
        }

        if (
            view.data_quality != "ok"
            or paid is None
            or required_fields.intersection(view.missing_fields)
        ):
            return result(
                "needs_review",
                "ERR_NEEDS_REVIEW_DATA_ANOMALY",
                "Dữ liệu đơn hàng thiếu hoặc tiền chưa khớp; cần nhân viên kiểm tra.",
                requires_approval=False,
            )

        current_time = view.business_time or now_utc()

        # Kiểm tra yêu cầu đang hoạt động trên đơn
        existing_request_id = await session.scalar(
            select(ActionRequest.request_id).where(
                ActionRequest.order_id == order_id,
                ActionRequest.is_active.is_(True),
            )
        )

        if existing_request_id is not None:
            return result(
                "ineligible",
                "ERR_ACTIVE_REQUEST_EXISTS",
                "Đơn đã có một yêu cầu đang hoạt động chờ xử lý.",
                "POL-AMZ-ORD-02",
                "AMZ-ORD-CANCEL-POST",
                requires_approval=False,
            )

        # Lịch sử hoàn tiền đã thực thi
        amounts = list(
            (
                await session.scalars(
                    select(SimulatedExecution.amount_centavos)
                    .join(
                        ActionRequest,
                        SimulatedExecution.request_id == ActionRequest.request_id,
                    )
                    .where(
                        ActionRequest.order_id == order_id,
                        SimulatedExecution.result_status == "simulated_succeeded",
                    )
                )
            ).all()
        )

        refunded = sum(amounts)

        if any(amount < 0 for amount in amounts) or refunded > paid:
            return result(
                "needs_review",
                "ERR_INVALID_REFUND_HISTORY",
                "Lịch sử thực thi có số tiền bất thường.",
                requires_approval=False,
            )

        if paid > 0 and refunded >= paid:
            return result(
                "ineligible",
                "ERR_ALREADY_REFUNDED",
                "Đơn hàng đã được hoàn tiền đầy đủ trước đó.",
                "POL-AMZ-REF-10",
                "AMZ-REF-PARTIAL-RETURN",
                requires_approval=False,
            )

        if payload.action_type == "refund" and paid == 0:
            return result(
                "ineligible",
                "ERR_NO_REFUNDABLE_PAYMENT",
                "Đơn không có số tiền thanh toán dương để hoàn.",
                "POL-AMZ-REF-01",
                "AMZ-REF-TIME-CARD",
                requires_approval=False,
            )

        # Đánh giá theo chuẩn chính sách Amazon Production
        customer_id = principal.customer_id_mapping or principal.principal_id
        decision = self.engine.evaluate_action_eligibility(
            order={
                **view.model_dump(),
                "customer_id": customer_id,
                "paid_total_centavos": paid,
                "items_count": len(view.items),
                "payments_count": len(view.payments),
                "money_matched": (view.money.difference_centavos == 0),
            },
            action_type=payload.action_type,
            current_time=current_time,
            requester_customer_id=customer_id,
            dispute_type=payload.dispute_type,
            has_active_request=False,
            total_refunded_centavos=refunded,
            money_matched=(view.money.difference_centavos == 0),
        )

        statuses: dict[str, EligibilityStatus] = {
            "eligible": "eligible",
            "ineligible": "ineligible",
            "needs_review": "needs_review",
            "conflict": "ineligible",
            "access_denied": "ineligible",
        }

        status = statuses.get(decision.status, "needs_review")

        return result(
            status=status,
            reason=decision.reason_code,
            message=decision.message,
            rule_id=decision.rule_id,
            clause_id=decision.policy_clause_id,
            amount=(decision.amount_centavos if status == "eligible" else 0),
            requires_approval=decision.requires_approval,
        )
