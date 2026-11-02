"""Unit tests for M3-01: Authentication endpoints and role switching — PRD §4, §12."""

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from order_care.app import app
from order_care.db.models import Principal, UserSession


@pytest.mark.anyio
async def test_get_demo_accounts():
    """Kiểm tra API trả về danh sách tài khoản demo phục vụ portfolio."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/auth/demo-accounts")
        assert res.status_code == 200
        data = res.json()
        assert len(data) >= 3
        usernames = {acc["username"] for acc in data}
        assert "customer_1" in usernames
        assert "agent_1" in usernames
        assert "approver_1" in usernames


@pytest.mark.anyio
async def test_login_demo_account_success():
    """Kiểm tra đăng nhập tài khoản demo trả về cookie và CSRF token."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Mock transaction_scope to return a session with mock authenticate
        mock_principal = Principal(
            principal_id="princ_cust_01",
            username="customer_1",
            password_hash="mock_hash",
            role="customer",
            full_name="Ana Silva",
            customer_id_mapping="cust_olist_1",
        )
        mock_user_session = UserSession(
            session_id="sess_test_123",
            session_token_hash="hash_123",
            principal_id="princ_cust_01",
            csrf_token="csrf_token_secret_123",
            is_revoked=False,
        )

        with patch("order_care.app.auth.authenticate", AsyncMock(return_value=mock_principal)), \
             patch("order_care.app.auth.create_session", AsyncMock(return_value=(mock_user_session, "raw_token_xyz"))):
            res = await client.post(
                "/auth/login",
                json={"username": "customer_1", "password": "DemoPassword@2026!"},
            )
            assert res.status_code == 200
            data = res.json()
            assert data["username"] == "customer_1"
            assert data["role"] == "customer"
            assert data["csrf_token"] == "csrf_token_secret_123"
            assert "order_care_session" in res.cookies


@pytest.mark.anyio
async def test_login_invalid_credentials():
    """Kiểm tra đăng nhập sai mật khẩu trả về 401."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        with patch("order_care.app.auth.authenticate", AsyncMock(return_value=None)):
            res = await client.post(
                "/auth/login",
                json={"username": "unknown_user", "password": "wrong_password"},
            )
            assert res.status_code == 401
            data = res.json()
            assert data["error_code"] == "ERR_UNAUTHORIZED"


@pytest.mark.anyio
async def test_logout_clears_cookie():
    """Kiểm tra đăng xuất xóa cookie phiên."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        with patch("order_care.app.auth.revoke_session", AsyncMock(return_value=True)):
            res = await client.post("/auth/logout")
            assert res.status_code == 200
            set_cookie = res.headers.get("set-cookie", "")
            assert "order_care_session" in set_cookie
            assert '""' in set_cookie or "max-age=0" in set_cookie.lower()
