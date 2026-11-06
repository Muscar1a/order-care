"""Kiểm thử tích hợp chu trình hoàn chỉnh hệ thống Order Care theo chuẩn Production."""

import hashlib
import uuid
import pytest
from httpx import ASGITransport, AsyncClient

from order_care.app import app
from order_care.db.models import Principal
from order_care.db.session import async_session_factory


def hash_transit(pwd: str) -> str:
    salt_prefix = "order_care_auth_v1:"
    return hashlib.sha256((salt_prefix + pwd).encode("utf-8")).hexdigest()


@pytest.mark.anyio
async def test_full_production_checkout_and_cancel_flow():
    """Chu trình hoàn chỉnh: Đăng ký -> Mua hàng -> Tự hủy đơn AMZ-ORD-CANCEL-PRE -> Hoàn tiền tự động 100%."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Đăng ký tài khoản khách hàng mới
        email = f"prod_customer_{uuid.uuid4().hex[:6]}@example.com"
        raw_pwd = "P@ssw0rdSecure2026!"
        transit_digest = hash_transit(raw_pwd)

        reg_res = await client.post(
            "/auth/register",
            json={
                "email": email,
                "password": transit_digest,
                "full_name": "Nguyen Van A",
            },
        )
        assert reg_res.status_code == 201, reg_res.text
        user_data = reg_res.json()
        csrf_token = user_data["csrf_token"]
        headers = {"X-CSRF-Token": csrf_token}

        # 2. Duyệt danh mục sản phẩm
        catalog_res = await client.get("/products", headers=headers)
        assert catalog_res.status_code == 200
        products = catalog_res.json()["products"]
        assert len(products) > 0
        product = products[0]

        # 3. Mua hàng (Checkout)
        checkout_res = await client.post(
            "/customer/checkout",
            headers=headers,
            json={
                "payment_type": "credit_card",
                "items": [{"product_id": product["product_id"], "quantity": 1}],
            },
        )
        assert checkout_res.status_code == 201, checkout_res.text
        order_info = checkout_res.json()
        order_id = order_info["order_id"]
        assert order_info["order_status"] == "processing"

        # 4. Tra cứu đơn hàng vừa tạo trong danh sách của khách
        orders_res = await client.get("/orders", headers=headers)
        assert orders_res.status_code == 200
        order_list = orders_res.json()["orders"]
        assert any(o["order_id"] == order_id for o in order_list)

        # 5. Kiểm tra điều kiện hủy đơn theo AMZ-ORD-CANCEL-PRE
        elig_res = await client.get(
            f"/orders/{order_id}/eligibility?action_type=cancel",
            headers=headers,
        )
        assert elig_res.status_code == 200, elig_res.text
        elig_data = elig_res.json()
        assert elig_data["status"] == "eligible"
        assert elig_data["policy_clause_ids"] == ["AMZ-ORD-CANCEL-PRE"]
        assert elig_data["requires_approval"] is False  # Tự động thực thi 100%
        assert elig_data["amount_centavos"] == order_info["order_total_centavos"]

        # 6. Tạo báo giá hủy đơn (ActionQuote)
        quote_res = await client.post(
            f"/orders/{order_id}/quotes",
            headers=headers,
            json={
                "action_type": "cancel",
                "reason": "Khách hàng đổi ý muốn mua sản phẩm khác",
            },
        )
        assert quote_res.status_code == 201, quote_res.text
        quote_data = quote_res.json()
        conf_token = quote_data["confirmation_token"]

        # 7. Khách xác nhận hủy đơn -> Kích hoạt hủy và hoàn tiền ngay lập tức
        cancel_res = await client.post(
            "/action-requests/cancel",
            headers=headers,
            json={"confirmation_token": conf_token},
        )
        assert cancel_res.status_code == 201, cancel_res.text
        cancel_req_data = cancel_res.json()
        assert cancel_req_data["status"] == "approved"  # Đã tự động duyệt và thực thi!

        # 8. Kiểm tra trạng thái đơn hàng đã chuyển thành canceled
        get_order_res = await client.get(f"/orders/{order_id}", headers=headers)
        assert get_order_res.status_code == 200
        updated_order = get_order_res.json()
        assert updated_order["order_status"] == "canceled"

        # 9. Thử hủy lại đơn đã canceled -> Ineligible
        elig_again = await client.get(
            f"/orders/{order_id}/eligibility?action_type=cancel",
            headers=headers,
        )
        assert elig_again.status_code == 200
        assert elig_again.json()["status"] == "ineligible"


@pytest.mark.anyio
async def test_order_post_shipment_cancel_blocked():
    """Kiểm tra đơn hàng đã bàn giao vận chuyển (shipped) bị khóa tự hủy theo AMZ-ORD-CANCEL-POST."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Đăng ký khách hàng mới
        email = f"prod_customer_{uuid.uuid4().hex[:6]}@example.com"
        reg_res = await client.post(
            "/auth/register",
            json={
                "email": email,
                "password": hash_transit("StrongPass!123"),
                "full_name": "Tran Van B",
            },
        )
        csrf_token = reg_res.json()["csrf_token"]
        headers = {"X-CSRF-Token": csrf_token}

        # 2. Tạo đơn
        catalog_res = await client.get("/products", headers=headers)
        product = catalog_res.json()["products"][0]
        checkout_res = await client.post(
            "/customer/checkout",
            headers=headers,
            json={
                "payment_type": "credit_card",
                "items": [{"product_id": product["product_id"], "quantity": 1}],
            },
        )
        order_id = checkout_res.json()["order_id"]

        # 3. Chuyển trạng thái đơn sang shipped (bàn giao vận chuyển)
        trans_res = await client.post(
            f"/orders/{order_id}/transition-status",
            headers=headers,
            json={"new_status": "shipped"},
        )
        assert trans_res.status_code == 200
        assert trans_res.json()["order_status"] == "shipped"

        # 4. Kiểm tra điều kiện hủy đơn -> Bị từ chối theo AMZ-ORD-CANCEL-POST
        elig_res = await client.get(
            f"/orders/{order_id}/eligibility?action_type=cancel",
            headers=headers,
        )
        assert elig_res.status_code == 200
        elig_data = elig_res.json()
        assert elig_data["status"] == "ineligible"
        assert elig_data["policy_clause_ids"] == ["AMZ-ORD-CANCEL-POST"]
        assert elig_data["reason_codes"] == ["ERR_CANNOT_CANCEL_HANDED_TO_CARRIER"]
