"""Dịch vụ đánh giá điều kiện thực thi hành động (EligibilityService).

Hỗ trợ đồng bộ hai chuẩn chính sách:
- DEMO-1.0: Dành cho bộ dữ liệu synthetic và kịch bản kiểm thử M1 (POL-01 đến POL-11).
- AMAZON-1.0: Dành cho vận hành thực tế và các luồng thương mại live (AMZ-ORD-CANCEL, AMZ-SHIP, AMZ-RET).
"""

import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.core.time_context import (
    now_utc,
    parse_datetime_flexible,
    to_utc,
)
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
from order_care.rules.demo1 import Demo1Engine

ROOT = Path(__file__).resolve().parents[2]


class EligibilityService:
    def __init__(self, version: str = "DEMO-1.0"):
        self.orders = OrderService()
        self.amazon_engine = AmazonPolicyEngine()
        self.demo1_engine = Demo1Engine()
        self.version = version

        start = parse_datetime_flexible(self.demo1_engine.spec["effective_from"])
        end = parse_datetime_flexible(self.demo1_engine.spec["effective_to"])
        self.effective_from = to_utc(start)
        self.effective_to = to_utc(end)

        corpus_data = json.loads(
            (ROOT / "data/policies/policy_corpus.json").read_text(encoding="utf-8")
        )
        all_clauses = corpus_data.get("clauses", [])

        # Bộ điều khoản DEMO-1.0
        self.clauses = {
            c["clause_id"]: c
            for c in all_clauses
            if c.get("policy_version") == "DEMO-1.0"
        }
        # Bộ điều khoản AMAZON-1.0
        self.amazon_clauses = {
            c["clause_id"]: c
            for c in all_clauses
            if c.get("policy_version") == "AMAZON-1.0"
        }

    async def check_action_eligibility(
        self,
        session: AsyncSession,
        principal: Principal,
        order_id: str,
        payload: EligibilityInput,
    ) -> EligibilityOutput:
        view: OrderOutput | None = None
        existing_request_id: str | None = None

        try:
            view = await self.orders.get_order(
                session,
                principal,
                order_id,
            )
        except OrderContextError:
            view = None

        is_m1 = bool(
            view is None
            or view.dataset_release_id == "m1-tests-v1"
            or view.is_scenario_override
            or (view.scenario_id and "m1" in str(view.scenario_id))
        )

        active_version = "DEMO-1.0" if is_m1 else "AMAZON-1.0"
        active_clauses = self.clauses if is_m1 else self.amazon_clauses

        def result(
            status: EligibilityStatus,
            reason: str,
            message: str,
            rule_id: str = "POL-09",
            clause_id: str = "COMP-02",
            amount: int = 0,
            requires_approval: bool = False,
        ) -> EligibilityOutput:
            clause = active_clauses.get(clause_id)
            clause_ids = [clause_id] if clause is not None else []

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
                policy_version=active_version,
                dataset_release_id=(view.dataset_release_id if view else None),
                scenario_id=(view.scenario_id if view else None),
                business_time=(view.business_time if view else now_utc()),
                existing_request_id=existing_request_id,
                data_issues=(view.issues if view else []),
            )

        if view is None:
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
        if is_m1:
            required_fields.update({"dataset_release_id", "source_type"})

        if (
            view.data_quality != "ok"
            or paid is None
            or required_fields.intersection(view.missing_fields)
            or (is_m1 and view.source_type == "raw" and not view.is_scenario_override)
        ):
            return result(
                "needs_review",
                "ERR_NEEDS_REVIEW_DATA_ANOMALY",
                "Dữ liệu đơn hàng thiếu hoặc tiền chưa khớp; cần nhân viên kiểm tra.",
                requires_approval=False,
            )

        if is_m1:
            if view.business_time is None:
                return result(
                    "needs_review",
                    "ERR_BUSINESS_TIME_REQUIRED",
                    "Bản chụp nguồn chưa có ngày nghiệp vụ để xét hành động.",
                    requires_approval=False,
                )
            if not (self.effective_from <= to_utc(view.business_time) <= self.effective_to):
                return result(
                    "needs_review",
                    "ERR_POLICY_OUTSIDE_EFFECTIVE_PERIOD",
                    "Ngày nghiệp vụ nằm ngoài hiệu lực chính sách.",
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
                "POL-10",
                "APP-02",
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
                "POL-11",
                "REF-04",
                requires_approval=False,
            )

        if is_m1 and refunded > 0:
            return result(
                "needs_review",
                "ERR_PARTIAL_REFUND_HISTORY",
                "Bản đầu chỉ hỗ trợ hoàn toàn đơn; lịch sử hoàn một phần cần xác minh.",
                requires_approval=False,
            )

        if payload.action_type == "refund" and paid == 0:
            return result(
                "ineligible",
                "ERR_NO_REFUNDABLE_PAYMENT",
                "Đơn không có số tiền thanh toán dương để hoàn.",
                "POL-07",
                "REF-02",
                requires_approval=False,
            )

        # Chọn động cơ đánh giá phù hợp
        if is_m1:
            decision = self.demo1_engine.evaluate_action_eligibility(
                order={
                    **view.model_dump(),
                    "customer_id": principal.customer_id_mapping,
                    "paid_total_centavos": paid,
                    "items_count": len(view.items),
                    "payments_count": len(view.payments),
                    "money_matched": (view.money.difference_centavos == 0),
                },
                action_type=payload.action_type,
                business_time=view.business_time,
                requester_customer_id=principal.customer_id_mapping,
                dispute_type=payload.dispute_type,
                total_refunded_centavos=refunded,
            )
        else:
            decision = self.amazon_engine.evaluate_action_eligibility(
                order={
                    **view.model_dump(),
                    "customer_id": principal.customer_id_mapping or principal.principal_id,
                    "paid_total_centavos": paid,
                    "items_count": len(view.items),
                    "payments_count": len(view.payments),
                    "money_matched": (view.money.difference_centavos == 0),
                },
                action_type=payload.action_type,
                current_time=current_time,
                requester_customer_id=principal.customer_id_mapping
                or principal.principal_id,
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
            amount=(decision.amount_centavos if not is_m1 else (paid if status == "eligible" else 0)),
            requires_approval=(True if is_m1 else decision.requires_approval),
        )
