"""Tests for shopping catalog and customer checkout endpoints."""

from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from order_care.app import app
from order_care.db.models import Principal, UserSession


@asynccontextmanager
async def mock_tx_scope():
    mock_session = AsyncMock()
    mock_session.add = lambda x: None
    mock_session.flush = AsyncMock()
    yield mock_session


@pytest.fixture
def mock_customer():
    return Principal(
        principal_id="princ_cust_shopping",
        username="customer_1",
        password_hash="mock_hash",
        role="customer",
        full_name="Ana Shopping",
        customer_id_mapping="cust_olist_1",
    )


@pytest.fixture
def mock_customer_session(mock_customer):
    return UserSession(
        session_id="sess_cust_shop",
        session_token_hash="hash_cust_shop",
        principal_id=mock_customer.principal_id,
        csrf_token="csrf_shop_secret",
        is_revoked=False,
    )


@pytest.mark.anyio
async def test_list_products_catalog():
    """Kiểm tra API danh mục sản phẩm trả về danh sách, phân loại và số lượng."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/products")
        assert res.status_code == 200
        data = res.json()
        assert "products" in data
        assert "categories" in data
        assert data["total"] > 0
        assert len(data["products"]) == data["total"]

        first_prod = data["products"][0]
        assert "product_id" in first_prod
        assert "price_centavos" in first_prod
        assert "price_brl" in first_prod
        assert "category_name_vi" in first_prod
        assert "name_vi" in first_prod


@pytest.mark.anyio
async def test_list_products_filter_category_and_search():
    """Kiểm tra lọc theo danh mục và tìm kiếm từ khóa."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/products?category=utilidades_domesticas")
        assert res.status_code == 200
        data = res.json()
        for prod in data["products"]:
            assert prod["category"] == "utilidades_domesticas"

        res_search = await client.get("/products?search=bluetooth")
        assert res_search.status_code == 200
        search_data = res_search.json()
        assert search_data["total"] >= 1


@pytest.mark.anyio
async def test_customer_checkout_success(mock_customer, mock_customer_session):
    """Khách hàng đặt hàng thành công từ giỏ hàng."""
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_token_cust"},
    ) as client:
        # Lấy sản phẩm đầu tiên
        res_cat = await client.get("/products")
        prod_id = res_cat.json()["products"][0]["product_id"]

        with (
            patch("order_care.app.transaction_scope", mock_tx_scope),
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_customer_session, mock_customer)),
            ),
        ):
            res_checkout = await client.post(
                "/customer/checkout",
                json={
                    "items": [{"product_id": prod_id, "quantity": 2}],
                    "payment_type": "credit_card",
                },
                headers={"X-CSRF-Token": mock_customer_session.csrf_token},
            )
            assert res_checkout.status_code == 201
            out = res_checkout.json()
            assert out["order_id"].startswith("ord_shop_")
            assert out["order_status"] == "processing"
            assert out["items_count"] == 2
            assert out["order_total_centavos"] > 0
            assert "estimated_delivery_date" in out


@pytest.mark.anyio
async def test_non_customer_cannot_checkout():
    """Nhân viên hoặc người duyệt không thể đặt đơn mua sắm."""
    agent_principal = Principal(
        principal_id="princ_agent_01",
        username="agent_1",
        password_hash="mock_hash",
        role="agent",
        full_name="Beatriz Support",
        customer_id_mapping=None,
    )
    agent_session = UserSession(
        session_id="sess_agent_shop",
        session_token_hash="hash_agent_shop",
        principal_id=agent_principal.principal_id,
        csrf_token="csrf_shop_secret",
        is_revoked=False,
    )
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_token_agent"},
    ) as client:
        with (
            patch("order_care.app.transaction_scope", mock_tx_scope),
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(agent_session, agent_principal)),
            ),
        ):
            res = await client.post(
                "/customer/checkout",
                json={
                    "items": [
                        {
                            "product_id": "01bacce2c74317ed2524bcaabae2e9d4",
                            "quantity": 1,
                        }
                    ]
                },
                headers={"X-CSRF-Token": agent_session.csrf_token},
            )
            assert res.status_code == 403


@pytest.mark.anyio
async def test_checkout_nonexistent_product_returns_404(
    mock_customer, mock_customer_session
):
    """Đặt hàng với mã sản phẩm không tồn tại trả về 404."""
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_token_cust"},
    ) as client:
        with (
            patch("order_care.app.transaction_scope", mock_tx_scope),
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_customer_session, mock_customer)),
            ),
        ):
            res = await client.post(
                "/customer/checkout",
                json={
                    "items": [{"product_id": "nonexistent_prod_12345", "quantity": 1}]
                },
                headers={"X-CSRF-Token": mock_customer_session.csrf_token},
            )
            assert res.status_code == 404
