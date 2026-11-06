from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ItemOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_item_id: int
    product_id: str
    product_name: str | None = None
    product_name_vi: str | None = None
    product_name_en: str | None = None
    category: str | None = None
    category_name_vi: str | None = None
    category_name_en: str | None = None
    seller_id: str
    price_centavos: int
    freight_value_centavos: int


class PaymentOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    payment_sequential: int
    payment_type: str
    payment_installments: int
    payment_value_centavos: int


class MoneyOutput(BaseModel):
    currency: Literal["BRL"] = "BRL"
    items_total_centavos: int | None
    freight_total_centavos: int | None
    order_total_centavos: int | None
    paid_total_centavos: int | None
    difference_centavos: int | None
    paid_total_brl: str | None
    issues: list[str]


class OrderOutput(BaseModel):
    order_id: str
    order_status: str | None

    source_type: Literal["raw", "synthetic", "unknown"]
    dataset_release_id: str | None
    scenario_id: str | None
    view_mode: Literal["source_snapshot", "scenario"]
    business_time: datetime | None
    naive_timestamp_timezone: str = "America/Sao_Paulo"

    order_purchase_timestamp: datetime | None
    order_approved_at: datetime | None
    order_delivered_carrier_date: datetime | None
    order_delivered_customer_date: datetime | None
    order_estimated_delivery_date: datetime | None

    missing_fields: list[str]
    hidden_fields: list[str]
    data_quality: Literal["ok", "needs_review"]
    issues: list[str]

    money: MoneyOutput
    items: list[ItemOutput]
    payments: list[PaymentOutput]


class OrderPage(BaseModel):
    orders: list[OrderOutput]
    next_cursor: str | None
