"""Order, order items, and payment component models — PRD §6.2, §6.3."""

from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from order_care.db.models.base import Base


class Order(Base):
    __tablename__ = "orders"

    order_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    order_status: Mapped[str] = mapped_column(String(32), nullable=False)
    order_purchase_timestamp: Mapped[str] = mapped_column(String(32), nullable=False)
    order_approved_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    order_delivered_carrier_date: Mapped[str | None] = mapped_column(
        String(32), nullable=True
    )
    order_delivered_customer_date: Mapped[str | None] = mapped_column(
        String(32), nullable=True
    )
    order_estimated_delivery_date: Mapped[str] = mapped_column(
        String(32), nullable=False
    )
    is_scenario_override: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    payments: Mapped[list["PaymentComponent"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    source_type: Mapped[str | None] = mapped_column(String(32), nullable=True)

    dataset_release_id: Mapped[str | None] = mapped_column(
        ForeignKey(
            "dataset_releases.release_id",
            name="fk_orders_dataset_release",
        ),
        nullable=True,
    )
    scenario_id: Mapped[str | None] = mapped_column(
        ForeignKey(
            "scenarios.scenario_id",
            name="fk_orders_scenario",
        ),
        nullable=True,
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.order_id", ondelete="CASCADE"), primary_key=True
    )
    order_item_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[str] = mapped_column(String(64), nullable=False)
    seller_id: Mapped[str] = mapped_column(String(64), nullable=False)
    price_centavos: Mapped[int] = mapped_column(Integer, nullable=False)
    freight_value_centavos: Mapped[int] = mapped_column(Integer, nullable=False)

    order: Mapped["Order"] = relationship(back_populates="items")


class PaymentComponent(Base):
    __tablename__ = "payment_components"

    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.order_id", ondelete="CASCADE"), primary_key=True
    )
    payment_sequential: Mapped[int] = mapped_column(Integer, primary_key=True)
    payment_type: Mapped[str] = mapped_column(String(32), nullable=False)
    payment_installments: Mapped[int] = mapped_column(Integer, nullable=False)
    payment_value_centavos: Mapped[int] = mapped_column(Integer, nullable=False)

    order: Mapped["Order"] = relationship(back_populates="payments")
