"""Unit tests for M3-03: Policy clause drawer and citation lookup — PRD §10.2, §12.1."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from order_care.app import app
from order_care.db.models import Principal, UserSession
from order_care.policies.schemas import PolicyClauseOutput


@pytest.fixture
def mock_customer():
    return Principal(
        principal_id="princ_cust_01",
        username="customer_1",
        password_hash="mock_hash",
        role="customer",
        full_name="Ana Silva",
        customer_id_mapping="cust_olist_1",
    )


@pytest.fixture
def mock_session(mock_customer):
    return UserSession(
        session_id="sess_test_123",
        session_token_hash="hash_123",
        principal_id=mock_customer.principal_id,
        csrf_token="csrf_token_secret_123",
        is_revoked=False,
    )


@pytest.fixture
def sample_clause_vi():
    return PolicyClauseOutput(
        clause_id="CANC-01",
        rule_id="POL-03",
        topic="cancellation",
        language="vi",
        title="Hủy đơn khi chưa bàn giao vận chuyển",
        text_content="Khách hàng được quyền yêu cầu hủy đơn hàng nếu đơn hàng chưa bàn giao cho bên vận chuyển.",
        policy_version="DEMO-1.0",
        effective_from=datetime(2016, 1, 1, tzinfo=UTC),
        effective_to=datetime(2018, 12, 31, tzinfo=UTC),
        score=1.0,
    )


@pytest.fixture
def sample_clause_en():
    return PolicyClauseOutput(
        clause_id="CANC-01",
        rule_id="POL-03",
        topic="cancellation",
        language="en",
        title="Order Cancellation Prior to Carrier Handover",
        text_content="Customers are entitled to request order cancellation before the order is handed over to the carrier.",
        policy_version="DEMO-1.0",
        effective_from=datetime(2016, 1, 1, tzinfo=UTC),
        effective_to=datetime(2018, 12, 31, tzinfo=UTC),
        score=1.0,
    )


@pytest.mark.anyio
async def test_policy_clause_unauthorized_requires_auth():
    """Kiểm tra truy cập điều khoản khi chưa xác thực bị từ chối 401 — kiểm tra quyền."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/policies/DEMO-1.0/clauses/CANC-01")
        assert res.status_code == 401


@pytest.mark.anyio
async def test_policy_clause_authenticated_success_vi(
    mock_customer, mock_session, sample_clause_vi
):
    """Kiểm tra đọc điều khoản tiếng Việt khi đã đăng nhập trả về đúng tên, phiên bản và nội dung."""
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_session_token_123"},
    ) as client:
        with (
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_session, mock_customer)),
            ),
            patch(
                "order_care.app.get_clause_by_id",
                AsyncMock(return_value=sample_clause_vi),
            ),
        ):
            res = await client.get("/policies/DEMO-1.0/clauses/CANC-01?language=vi")
            assert res.status_code == 200
            data = res.json()
            assert data["clause_id"] == "CANC-01"
            assert data["rule_id"] == "POL-03"
            assert data["policy_version"] == "DEMO-1.0"
            assert data["language"] == "vi"
            assert data["title"] == "Hủy đơn khi chưa bàn giao vận chuyển"
            assert "Khách hàng được quyền yêu cầu hủy đơn hàng" in data["text_content"]


@pytest.mark.anyio
async def test_policy_clause_bilingual_en(
    mock_customer, mock_session, sample_clause_en
):
    """Kiểm tra đọc điều khoản với language=en trả về văn bản tiếng Anh."""
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_session_token_123"},
    ) as client:
        with (
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_session, mock_customer)),
            ),
            patch(
                "order_care.app.get_clause_by_id",
                AsyncMock(return_value=sample_clause_en),
            ),
        ):
            res = await client.get("/policies/DEMO-1.0/clauses/CANC-01?language=en")
            assert res.status_code == 200
            data = res.json()
            assert data["language"] == "en"
            assert data["title"] == "Order Cancellation Prior to Carrier Handover"


@pytest.mark.anyio
async def test_policy_clause_not_found(mock_customer, mock_session):
    """Kiểm tra mã điều khoản không tồn tại trả về lỗi 404."""
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_session_token_123"},
    ) as client:
        with (
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_session, mock_customer)),
            ),
            patch("order_care.app.get_clause_by_id", AsyncMock(return_value=None)),
        ):
            res = await client.get("/policies/DEMO-1.0/clauses/NON_EXISTENT_999")
            assert res.status_code == 404
            data = res.json()
            assert "detail" in data
