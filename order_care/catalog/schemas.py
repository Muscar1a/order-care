"""Schemas for Product Catalog and Shopping Checkout."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ProductItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id: str
    category: str
    category_name_vi: str
    category_name_en: str
    name_vi: str
    name_en: str
    description_vi: str
    description_en: str
    price_centavos: int
    price_brl: str
    freight_centavos: int
    freight_brl: str
    weight_g: int
    length_cm: int
    height_cm: int
    width_cm: int
    photos_qty: int
    rating: float
    review_count: int
    badge: str | None = None


class CategoryItem(BaseModel):
    id: str
    name_vi: str
    name_en: str
    count: int


class ProductCatalogOutput(BaseModel):
    products: list[ProductItem]
    categories: list[CategoryItem]
    total: int


class CheckoutItemInput(BaseModel):
    product_id: str = Field(min_length=1, max_length=64)
    quantity: int = Field(default=1, ge=1, le=10)


class CheckoutInput(BaseModel):
    items: list[CheckoutItemInput] = Field(min_length=1, max_length=20)
    payment_type: Literal["credit_card", "boleto", "voucher", "debit_card"] = (
        "credit_card"
    )
    shipping_address: str | None = Field(default=None, max_length=255)


class CheckoutOutput(BaseModel):
    order_id: str
    order_status: str
    items_count: int
    items_total_centavos: int
    freight_total_centavos: int
    order_total_centavos: int
    order_total_brl: str
    estimated_delivery_date: str
    purchase_timestamp: str
    source_type: str = "synthetic"
