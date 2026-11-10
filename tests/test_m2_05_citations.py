"""Unit tests for M2-05 policy citation verification and rendering — PRD M2-05, §10.2."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from order_care.app import app
from order_care.db.models import Principal
from order_care.policies import (
    PolicyClauseOutput,
    format_policy_citation,
    verify_policy_citation,
)


def _make_mock_clause_output(
    clause_id: str = "CANC-01",
    title: str = "Hủy đơn khi chưa bàn giao vận chuyển",
    version: str = "DEMO-1.0",
) -> PolicyClauseOutput:
    return PolicyClauseOutput(
        clause_id=clause_id,
        rule_id="POL-03",
        topic="cancellation",
        language="vi",
        title=title,
        text_content="Khách hàng được quyền yêu cầu hủy đơn hàng...",
        policy_version=version,
        effective_from=datetime(2016, 1, 1, 0, 0, 0, tzinfo=UTC),
        effective_to=datetime(2018, 12, 31, 23, 59, 59, tzinfo=UTC),
        score=1.0,
    )


@pytest.mark.anyio
async def test_verify_policy_citation_valid():
    """Kiểm tra trích dẫn hợp lệ được xác thực thành công."""
    session = AsyncMock()
    clause_out = _make_mock_clause_output("CANC-01")

    with patch(
        "order_care.policies.service.get_clause_by_id",
        AsyncMock(return_value=clause_out),
    ):
        result = await verify_policy_citation(
            session,
            version="DEMO-1.0",
            clause_id="CANC-01",
            language="vi",
        )

    assert result.is_valid is True
    assert result.needs_review is False
    assert result.clause_id == "CANC-01"
    assert result.policy_version == "DEMO-1.0"
    assert result.clause is not None
    assert result.clause.title == "Hủy đơn khi chưa bàn giao vận chuyển"
    assert result.reason is None


@pytest.mark.anyio
async def test_verify_policy_citation_missing_triggers_needs_review():
    """Kiểm tra trích dẫn thiếu hoặc sai phiên bản tạo trạng thái needs_review."""
    session = AsyncMock()

    with patch(
        "order_care.policies.service.get_clause_by_id", AsyncMock(return_value=None)
    ):
        result = await verify_policy_citation(
            session,
            version="DEMO-1.0",
            clause_id="FAKE-99",
            language="vi",
        )

    assert result.is_valid is False
    assert result.needs_review is True
    assert result.clause is None
    assert "ERR_POLICY_CLAUSE_MISSING" in (result.reason or "")


def test_format_policy_citation_markdown_link():
    """Kiểm tra định dạng liên kết điều khoản mở được trong giao diện."""
    clause_out = _make_mock_clause_output("CANC-01", "Hủy đơn")
    formatted = format_policy_citation(clause_out)
    assert formatted == "[CANC-01: Hủy đơn](/policies/DEMO-1.0/clauses/CANC-01)"


@pytest.mark.anyio
async def test_http_get_policy_clause_by_id_success():
    """Kiểm tra gọi API GET /policies/{version}/clauses/{clause_id} trả 200."""
    clause_out = _make_mock_clause_output("CANC-01")
    mock_principal = MagicMock(spec=Principal)
    mock_principal.principal_id = "prin_cust_1"
    mock_principal.role = "customer"

    with (
        patch(
            "order_care.app.current_principal", AsyncMock(return_value=mock_principal)
        ),
        patch("order_care.app.get_clause_by_id", AsyncMock(return_value=clause_out)),
    ):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get(
                "/policies/DEMO-1.0/clauses/CANC-01",
                headers={"Authorization": "Bearer test-token"},
            )

    assert resp.status_code == 200
    data = resp.json()
    assert data["clause_id"] == "CANC-01"
    assert data["policy_version"] == "DEMO-1.0"
    assert data["title"] == "Hủy đơn khi chưa bàn giao vận chuyển"


@pytest.mark.anyio
async def test_http_get_policy_clause_by_id_not_found():
    """Kiểm tra gọi API điều khoản không tồn tại trả lỗi 404."""
    mock_principal = MagicMock(spec=Principal)
    mock_principal.principal_id = "prin_cust_1"
    mock_principal.role = "customer"

    with (
        patch(
            "order_care.app.current_principal", AsyncMock(return_value=mock_principal)
        ),
        patch("order_care.app.get_clause_by_id", AsyncMock(return_value=None)),
    ):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get(
                "/policies/DEMO-1.0/clauses/UNKNOWN-01",
                headers={"Authorization": "Bearer test-token"},
            )

    assert resp.status_code == 404
    data = resp.json()
    assert "detail" in data
