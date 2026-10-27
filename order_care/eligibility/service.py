import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.core.time_context import (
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
from order_care.rules.demo1 import ROOT, Demo1Engine


class EligibilityService:
    def __init__(self):
        self.engine = Demo1Engine()
        self.orders = OrderService()

        self.version = self.engine.spec["policy_version"]

        start = parse_datetime_flexible(self.engine.spec["effective_from"])
        end = parse_datetime_flexible(self.engine.spec["effective_to"])

        if start is None or end is None or to_utc(start) > to_utc(end):
            raise ValueError("Khoảng hiệu lực chính sách không hợp lệ.")

        self.effective_from = to_utc(start)
        self.effective_to = to_utc(end)

        corpus = json.loads(
            (ROOT / "data/policies/policy_corpus.json").read_text(encoding="utf-8")
        )

        self.clauses = {
            clause["clause_id"]: clause
            for clause in corpus["clauses"]
            if clause["policy_version"] == self.version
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

        def result(
            status: EligibilityStatus,
            reason: str,
            message: str,
            rule_id: str = "POL-09",
            clause_id: str = "COMP-02",
            amount: int = 0,
        ) -> EligibilityOutput:
            clause = self.clauses.get(clause_id)
            clause_ids = [clause_id] if clause is not None else []

            if clause is None:
                status = "needs_review"
                reason = "ERR_POLICY_CLAUSE_MISSING"
                message = "Thiếu điều khoản đúng phiên bản; cần nhân viên kiểm tra."
                amount = 0

            return EligibilityOutput(
                order_id=order_id,
                action_type=payload.action_type,
                status=status,
                amount_centavos=(amount if status == "eligible" else 0),
                requires_approval=status == "eligible",
                requires_human_review=status == "needs_review",
                reason_codes=[reason],
                rule_id=rule_id,
                message=message,
                policy_clause_ids=clause_ids,
                policy_version=self.version,
                dataset_release_id=(view.dataset_release_id if view else None),
                scenario_id=(view.scenario_id if view else None),
                business_time=(view.business_time if view else None),
                existing_request_id=existing_request_id,
                data_issues=view.issues if view else [],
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
                ("Ngữ cảnh tình huống không hợp lệ; cần nhân viên kiểm tra."),
            )

        paid = view.money.paid_total_centavos

        required_fields = {
            "order_purchase_timestamp",
            "order_estimated_delivery_date",
            "order_status",
            "items",
            "payments",
            "dataset_release_id",
            "source_type",
        }

        if (
            view.data_quality != "ok"
            or paid is None
            or required_fields.intersection(view.missing_fields)
        ):
            return result(
                "needs_review",
                "ERR_NEEDS_REVIEW_DATA_ANOMALY",
                (
                    "Dữ liệu thiếu, bất thường hoặc tiền chưa khớp; "
                    "cần nhân viên kiểm tra."
                ),
            )

        if view.business_time is None:
            return result(
                "needs_review",
                "ERR_BUSINESS_TIME_REQUIRED",
                ("Bản chụp nguồn chưa có ngày nghiệp vụ để xét hành động."),
            )

        if not (self.effective_from <= to_utc(view.business_time) <= self.effective_to):
            return result(
                "needs_review",
                "ERR_POLICY_OUTSIDE_EFFECTIVE_PERIOD",
                "Ngày nghiệp vụ nằm ngoài hiệu lực chính sách.",
            )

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
                "Đơn đã có yêu cầu đang hoạt động.",
                "POL-10",
                "APP-02",
            )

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
            )

        if paid > 0 and refunded == paid:
            return result(
                "ineligible",
                "ERR_ALREADY_REFUNDED",
                "Đơn đã hoàn toàn bộ tiền mô phỏng.",
                "POL-11",
                "REF-04",
            )

        if refunded > 0:
            return result(
                "needs_review",
                "ERR_PARTIAL_REFUND_HISTORY",
                (
                    "Bản đầu chỉ hỗ trợ hoàn toàn đơn; "
                    "lịch sử hoàn một phần cần xác minh."
                ),
            )

        if payload.action_type == "refund" and paid == 0:
            return result(
                "ineligible",
                "ERR_NO_REFUNDABLE_PAYMENT",
                ("Đơn không có số tiền thanh toán dương để hoàn."),
                "POL-07",
                "REF-02",
            )

        decision = self.engine.evaluate_action_eligibility(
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

        statuses: dict[str, EligibilityStatus] = {
            "eligible": "eligible",
            "ineligible": "ineligible",
            "needs_review": "needs_review",
            "conflict": "ineligible",
        }

        status = statuses.get(decision.status)

        if status is None:
            raise RuntimeError("Bộ quy tắc trả trạng thái không hợp lệ.")

        return result(
            status,
            decision.reason_code,
            decision.message,
            decision.rule_id,
            decision.policy_clause_id,
            paid if status == "eligible" else 0,
        )
