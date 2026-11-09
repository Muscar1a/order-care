from datetime import datetime
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from order_care.auth.guard import (
    AuthError,
    PermissionDeniedError,
    ResourceNotFoundError,
)
from order_care.catalog.service import catalog_service
from order_care.core.time_context import (
    now_utc,
    parse_datetime_flexible,
    to_sao_paulo,
    to_utc,
)
from order_care.db.models import DatasetRelease, Order, Principal, Scenario
from order_care.orders.schemas import (
    ItemOutput,
    MoneyOutput,
    OrderOutput,
    OrderPage,
    PaymentOutput,
)

TIME_FIELDS = (
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
)


class OrderContextError(AuthError):
    pass


def summarize_money(items, payments) -> MoneyOutput:
    def total(values):
        return sum(values) if values and all(value >= 0 for value in values) else None

    prices = [item.price_centavos for item in items]
    freight = [item.freight_value_centavos for item in items]
    paid = [payment.payment_value_centavos for payment in payments]

    items_total, freight_total, paid_total = map(
        total,
        (prices, freight, paid),
    )

    order_total = (
        items_total + freight_total
        if items_total is not None and freight_total is not None
        else None
    )
    difference = (
        paid_total - order_total
        if paid_total is not None and order_total is not None
        else None
    )

    issues = []

    if not items:
        issues.append("missing_items")

    if not payments:
        issues.append("missing_payments")

    if any(value < 0 for value in prices + freight + paid):
        issues.append("invalid_amounts")

    if any(
        payment.payment_type not in {"credit_card", "boleto", "voucher", "debit_card"}
        for payment in payments
    ):
        issues.append("unsupported_payment_type")

    if difference is not None and difference != 0:
        issues.append("amount_mismatch")

    return MoneyOutput(
        items_total_centavos=items_total,
        freight_total_centavos=freight_total,
        order_total_centavos=order_total,
        paid_total_centavos=paid_total,
        difference_centavos=difference,
        paid_total_brl=(
            f"BRL {paid_total // 100}.{paid_total % 100:02d}"
            if paid_total is not None
            else None
        ),
        issues=issues,
    )


def present_order(
    order: Order,
    scenario: Scenario | None,
    release: DatasetRelease | None,
) -> OrderOutput:
    is_scenario = bool(order.is_scenario_override or order.scenario_id)

    business_time = None
    scenario_id = None

    if is_scenario:
        if (
            scenario is None
            or order.source_type != "synthetic"
            or scenario.source_type != "synthetic"
            or release is None
            or scenario.dataset_release_id != release.release_id
        ):
            raise OrderContextError("Đơn giả lập thiếu ngữ cảnh dữ liệu hợp lệ.")

        parsed = parse_datetime_flexible(scenario.business_time)

        if parsed is None:
            raise OrderContextError("Thời điểm nghiệp vụ của tình huống không hợp lệ.")

        business_time = to_sao_paulo(parsed)
        scenario_id = scenario.scenario_id
    else:
        # Trong chế độ vận hành thực tế, dùng thời gian UTC hiện tại
        business_time = now_utc()

    money = summarize_money(order.items, order.payments)
    issues = list(money.issues)
    missing = [field for field in ("items", "payments") if not getattr(order, field)]
    hidden = []

    source_type: Literal["raw", "synthetic", "unknown"]
    if order.source_type == "raw":
        source_type = "raw"
    elif order.source_type in {"synthetic", "live"}:
        source_type = "synthetic"
    else:
        source_type = "unknown"
        missing.append("source_type")
        issues.append("unknown_source")

    if is_scenario and release is None:
        missing.append("dataset_release_id")
        issues.append("missing_dataset_release")

    times: dict[str, datetime | None] = {}
    actual_times = []

    for field in TIME_FIELDS:
        raw = getattr(order, field)
        parsed = parse_datetime_flexible(raw)

        if raw is None or not raw.strip():
            missing.append(field)
        elif parsed is None:
            issues.append(f"invalid_timestamp:{field}")

        value = to_sao_paulo(parsed) if parsed is not None else None
        if value is not None and field != "order_estimated_delivery_date":
            actual_times.append(value)

        if (
            is_scenario
            and business_time is not None
            and value is not None
            and field != "order_estimated_delivery_date"
            and value > business_time
        ):
            if field == "order_purchase_timestamp":
                raise OrderContextError("Đơn chưa tồn tại tại thời điểm nghiệp vụ.")

            hidden.append(field)
            value = None

        times[field] = value

    if actual_times != sorted(actual_times):
        issues.append("invalid_milestone_order")

    status = order.order_status
    status_milestone = {
        "approved": "order_approved_at",
        "shipped": "order_delivered_carrier_date",
        "delivered": "order_delivered_customer_date",
    }.get(status)

    if status_milestone in hidden:
        status = None
        issues.append("status_after_business_time")

    if not status:
        missing.append("order_status")

    return OrderOutput(
        order_id=order.order_id,
        order_status=status,
        source_type=source_type,
        dataset_release_id=release.release_id if release else None,
        scenario_id=scenario_id,
        view_mode="scenario" if is_scenario else "source_snapshot",
        business_time=business_time,
        order_purchase_timestamp=times["order_purchase_timestamp"],
        order_approved_at=times["order_approved_at"],
        order_delivered_carrier_date=times["order_delivered_carrier_date"],
        order_delivered_customer_date=times["order_delivered_customer_date"],
        order_estimated_delivery_date=times["order_estimated_delivery_date"],
        missing_fields=missing,
        hidden_fields=hidden,
        data_quality="needs_review" if issues else "ok",
        issues=issues,
        money=money,
        items=[
            ItemOutput(
                order_item_id=item.order_item_id,
                product_id=item.product_id,
                product_name=(
                    catalog_service.get_product(item.product_id).name_vi
                    if catalog_service.get_product(item.product_id)
                    else f"Sản phẩm {item.product_id[:8]}"
                ),
                product_name_vi=(
                    catalog_service.get_product(item.product_id).name_vi
                    if catalog_service.get_product(item.product_id)
                    else None
                ),
                product_name_en=(
                    catalog_service.get_product(item.product_id).name_en
                    if catalog_service.get_product(item.product_id)
                    else None
                ),
                category=(
                    catalog_service.get_product(item.product_id).category
                    if catalog_service.get_product(item.product_id)
                    else None
                ),
                category_name_vi=(
                    catalog_service.get_product(item.product_id).category_name_vi
                    if catalog_service.get_product(item.product_id)
                    else None
                ),
                category_name_en=(
                    catalog_service.get_product(item.product_id).category_name_en
                    if catalog_service.get_product(item.product_id)
                    else None
                ),
                seller_id=item.seller_id,
                price_centavos=item.price_centavos,
                freight_value_centavos=item.freight_value_centavos,
            )
            for item in sorted(
                order.items,
                key=lambda it: it.order_item_id,
            )
        ],
        payments=[
            PaymentOutput.model_validate(payment)
            for payment in sorted(
                order.payments,
                key=lambda payment: payment.payment_sequential,
            )
        ],
    )


class OrderService:
    @staticmethod
    def query(principal: Principal):
        # Trả về các đơn hàng thuộc quyền của người dùng đăng nhập
        customer_id = principal.customer_id_mapping or principal.principal_id
        if principal.role != "customer" or not customer_id:
            raise PermissionDeniedError(
                "Tài khoản chưa có quyền tra cứu đơn của khách."
            )

        return (
            select(Order, Scenario, DatasetRelease)
            .outerjoin(
                Scenario,
                Order.scenario_id == Scenario.scenario_id,
            )
            .outerjoin(
                DatasetRelease,
                Order.dataset_release_id == DatasetRelease.release_id,
            )
            .where(Order.customer_id == customer_id)
            .options(
                selectinload(Order.items),
                selectinload(Order.payments),
            )
        )

    async def list_orders(
        self,
        session: AsyncSession,
        principal: Principal,
        *,
        limit=20,
        after=None,
    ) -> OrderPage:
        if not 1 <= limit <= 100:
            raise ValueError("limit phải nằm trong khoảng 1–100.")

        if after is not None and not 1 <= len(after) <= 64:
            raise ValueError("after phải có 1–64 ký tự.")

        statement = self.query(principal)

        if after is not None:
            statement = statement.where(Order.order_id > after)

        rows = (
            await session.execute(
                statement.order_by(Order.order_id.desc()).limit(limit + 1)
            )
        ).all()

        return OrderPage(
            orders=[present_order(*row) for row in rows[:limit]],
            next_cursor=(rows[limit - 1][0].order_id if len(rows) > limit else None),
        )

    async def get_order(
        self,
        session: AsyncSession,
        principal: Principal,
        order_id: str,
    ) -> OrderOutput:
        row = (
            await session.execute(
                self.query(principal).where(Order.order_id == order_id)
            )
        ).one_or_none()

        if row is None:
            raise ResourceNotFoundError("Không tìm thấy đơn hàng.")

        return present_order(*row)

    async def transition_order_status(
        self,
        session: AsyncSession,
        order_id: str,
        new_status: str,
    ) -> Order:
        """Cập nhật trạng thái vòng đời đơn hàng phục vụ vận hành và thử nghiệm."""
        order = await session.get(Order, order_id)
        if not order:
            raise ResourceNotFoundError(f"Không tìm thấy đơn hàng {order_id}")

        now = now_utc()
        now_str = now.strftime("%Y-%m-%d %H:%M:%S")

        if new_status == "approved":
            order.order_status = "approved"
            order.order_approved_at = now_str
        elif new_status == "shipped":
            order.order_status = "shipped"
            if not order.order_approved_at:
                order.order_approved_at = now_str
            approved_dt = parse_datetime_flexible(order.order_approved_at)
            if approved_dt and to_utc(approved_dt) > now:
                order.order_approved_at = now_str
            order.order_delivered_carrier_date = now_str
        elif new_status == "delivered":
            order.order_status = "delivered"
            if not order.order_approved_at:
                order.order_approved_at = now_str
            if not order.order_delivered_carrier_date:
                order.order_delivered_carrier_date = now_str
            carrier_dt = parse_datetime_flexible(order.order_delivered_carrier_date)
            if carrier_dt and to_utc(carrier_dt) > now:
                order.order_delivered_carrier_date = now_str
            order.order_delivered_customer_date = now_str
        elif new_status == "canceled":
            order.order_status = "canceled"
        else:
            order.order_status = new_status

        await session.flush()
        return order
