"""Unit tests for M3-01: Production Authentication, Registration, and Security — PRD §4, §12."""

import hashlib
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from order_care.app import app
from order_care.auth.service import (
    InvalidEmailError,
    UserAlreadyExistsError,
)
from order_care.db.models import Principal, UserSession


@pytest.mark.anyio
async def test_register_new_customer_success():
    """Kiểm tra API đăng ký tài khoản khách hàng mới trả về 201, cookie HttpOnly và CSRF token."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        mock_principal = Principal(
            principal_id="princ_cust_new_01",
            username="new.user@example.com",
            password_hash="mock_argon2_hash",
            role="customer",
            full_name="Nguyễn Văn A",
            customer_id_mapping="cust_new_123",
        )
        mock_session = UserSession(
            session_id="sess_reg_123",
            session_token_hash="hash_reg_123",
            principal_id="princ_cust_new_01",
            csrf_token="csrf_reg_secret_123",
            is_revoked=False,
        )

        valid_digest = hashlib.sha256(
            b"order_care_auth_v1:SecurePass@2026!"
        ).hexdigest()

        with patch(
            "order_care.app.auth.register_user",
            AsyncMock(return_value=(mock_principal, mock_session, "raw_token_xyz")),
        ):
            res = await client.post(
                "/auth/register",
                json={
                    "email": "new.user@example.com",
                    "password": valid_digest,
                    "full_name": "Nguyễn Văn A",
                },
            )
            assert res.status_code == 201
            data = res.json()
            assert data["username"] == "new.user@example.com"
            assert data["role"] == "customer"
            assert data["full_name"] == "Nguyễn Văn A"
            assert data["customer_id_mapping"] == "cust_new_123"
            assert data["csrf_token"] == "csrf_reg_secret_123"
            assert "order_care_session" in res.cookies
            assert res.headers.get("X-CSRF-Token") == "csrf_reg_secret_123"


@pytest.mark.anyio
async def test_register_duplicate_email_conflict():
    """Kiểm tra đăng ký trùng email trả về mã lỗi 409 Conflict."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        valid_digest = hashlib.sha256(
            b"order_care_auth_v1:SecurePass@2026!"
        ).hexdigest()

        with patch(
            "order_care.app.auth.register_user",
            AsyncMock(
                side_effect=UserAlreadyExistsError("Địa chỉ email này đã được đăng ký.")
            ),
        ):
            res = await client.post(
                "/auth/register",
                json={
                    "email": "existing@example.com",
                    "password": valid_digest,
                    "full_name": "Existing User",
                },
            )
            assert res.status_code == 409
            data = res.json()
            assert data["error_code"] == "ERR_CONFLICT"


@pytest.mark.anyio
async def test_register_invalid_email_format():
    """Kiểm tra đăng ký với định dạng email không hợp lệ trả về 422."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        valid_digest = hashlib.sha256(
            b"order_care_auth_v1:SecurePass@2026!"
        ).hexdigest()

        with patch(
            "order_care.app.auth.register_user",
            AsyncMock(
                side_effect=InvalidEmailError(
                    "Địa chỉ email không đúng định dạng chuẩn RFC 5322."
                )
            ),
        ):
            res = await client.post(
                "/auth/register",
                json={
                    "email": "invalid_email_format",
                    "password": valid_digest,
                    "full_name": "Invalid User",
                },
            )
            assert res.status_code == 422
            data = res.json()
            assert data["error_code"] == "ERR_UNPROCESSABLE_ENTITY"


@pytest.mark.anyio
async def test_login_success():
    """Kiểm tra đăng nhập thành công trả về cookie và CSRF token."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        mock_principal = Principal(
            principal_id="princ_cust_01",
            username="ana.silva@example.com",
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

        with (
            patch(
                "order_care.app.auth.authenticate",
                AsyncMock(return_value=mock_principal),
            ),
            patch(
                "order_care.app.auth.create_session",
                AsyncMock(return_value=(mock_user_session, "raw_token_xyz")),
            ),
        ):
            res = await client.post(
                "/auth/login",
                json={"email": "ana.silva@example.com", "password": "mock_hex_digest"},
            )
            assert res.status_code == 200
            data = res.json()
            assert data["username"] == "ana.silva@example.com"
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
                json={"email": "unknown@example.com", "password": "wrong_password"},
            )
            assert res.status_code == 401
            data = res.json()
            assert data["error_code"] == "ERR_UNAUTHORIZED"


@pytest.mark.anyio
async def test_login_brute_force_lockout():
    """Kiểm tra tài khoản/IP bị khóa và trả về HTTP 429 sau 5 lần đăng nhập sai."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        with patch("order_care.app.auth.authenticate", AsyncMock(return_value=None)):
            target_email = "victim@example.com"
            # Thử 4 lần đầu: đều nhận 401
            for _ in range(4):
                res = await client.post(
                    "/auth/login",
                    json={"email": target_email, "password": "wrong_password"},
                )
                assert res.status_code == 401

            # Lần thứ 5 sai: kích hoạt lockout -> nhận 429
            res5 = await client.post(
                "/auth/login",
                json={"email": target_email, "password": "wrong_password"},
            )
            assert res5.status_code == 429
            assert "Retry-After" in res5.headers
            assert res5.json()["error_code"] == "ERR_RATE_LIMIT_EXCEEDED"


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
