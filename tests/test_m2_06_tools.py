"""Unit tests for M2-06 agent tools — PRD §10.1."""

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException

from order_care.agent.tools import (
    AGENT_TOOLS,
    ALLOWED_TOOL_NAMES,
    TOOLS_YAML_PATH,
    AgentToolExecutor,
    load_tools_from_yaml,
)
from order_care.db.models import Principal
from order_care.orders.schemas import OrderPage
from order_care.policies.schemas import PolicyClauseOutput


def _make_principal(
    role: str = "customer", principal_id: str = "prin_cust_1"
) -> Principal:
    p = MagicMock(spec=Principal)
    p.principal_id = principal_id
    p.role = role
    p.customer_id_mapping = "cust_olist_1"
    return p


def test_allowed_tools_matches_prd_spec():
    """Kiểm tra danh mục đúng 7 công cụ theo hợp đồng PRD §10.1."""
    expected_names = {
        "list_my_orders",
        "get_order",
        "search_policy",
        "check_action_eligibility",
        "create_support_case",
        "create_action_request",
        "get_case_status",
    }
    actual_names = {t.name for t in AGENT_TOOLS}
    assert actual_names == expected_names
    assert ALLOWED_TOOL_NAMES == expected_names


def test_load_tools_from_yaml():
    """Kiểm tra nạp định nghĩa công cụ từ tệp cấu hình tools.yaml."""
    assert TOOLS_YAML_PATH.exists()
    tools = load_tools_from_yaml(TOOLS_YAML_PATH)
    assert len(tools) == 7
    for t in tools:
        assert t.name
        assert t.description
        assert "type" in t.parameters
        assert t.parameters["type"] == "object"

    # Kiểm tra nạp tệp không tồn tại báo lỗi FileNotFoundError
    with pytest.raises(FileNotFoundError):
        load_tools_from_yaml(Path("non_existent_tools.yaml"))


def test_agent_disallows_approval_or_execution_tools():
    """Kiểm tra tác tử không được cấp công cụ duyệt hoặc thực thi tiền — PRD §9.3."""
    disallowed = [
        "submit_approval_decision",
        "execute_approved_request",
        "execute_refund",
        "approve_action",
    ]
    for name in disallowed:
        assert name not in ALLOWED_TOOL_NAMES


@pytest.mark.anyio
async def test_execute_disallowed_tool_returns_error():
    """Kiểm tra cố tình gọi công cụ không được phép bị từ chối an toàn."""
    executor = AgentToolExecutor()
    session = AsyncMock()
    principal = _make_principal()

    res = await executor.execute(
        session=session,
        principal=principal,
        tool_name="execute_approved_request",
        arguments={"request_id": "req_001"},
    )
    assert res["status"] == "error"
    assert res["error_code"] == "ERR_TOOL_NOT_ALLOWED"


@pytest.mark.anyio
async def test_tool_list_my_orders():
    """Kiểm tra công cụ list_my_orders gắn danh tính máy chủ."""
    mock_orders = MagicMock()
    mock_orders.list_orders = AsyncMock(
        return_value=OrderPage(orders=[], next_cursor=None)
    )
    executor = AgentToolExecutor(orders=mock_orders)

    session = AsyncMock()
    principal = _make_principal()

    res = await executor.execute(
        session=session,
        principal=principal,
        tool_name="list_my_orders",
        arguments={"limit": 5},
    )
    assert res["status"] == "success"
    mock_orders.list_orders.assert_awaited_once_with(
        session, principal, limit=5, after=None
    )


@pytest.mark.anyio
async def test_tool_get_order_cross_customer_denied():
    """Kiểm tra get_order từ chối khi đọc đơn của khách hàng khác."""
    mock_orders = MagicMock()
    mock_orders.get_order = AsyncMock(
        side_effect=HTTPException(status_code=404, detail="Không tìm thấy đơn hàng.")
    )
    executor = AgentToolExecutor(orders=mock_orders)

    session = AsyncMock()
    principal = _make_principal()

    res = await executor.execute(
        session=session,
        principal=principal,
        tool_name="get_order",
        arguments={"order_id": "foreign_order_999"},
    )
    assert res["status"] == "error"
    assert res["error_code"] == "HTTP_404"


@pytest.mark.anyio
async def test_tool_search_policy():
    """Kiểm tra công cụ search_policy gọi tầng truy xuất chính sách."""
    executor = AgentToolExecutor()
    session = AsyncMock()
    principal = _make_principal()

    mock_clause = PolicyClauseOutput(
        clause_id="CANC-01",
        rule_id="POL-03",
        topic="cancellation",
        language="vi",
        title="Hủy đơn",
        text_content="Nội dung điều khoản...",
        policy_version="DEMO-1.0",
        effective_from=datetime(2016, 1, 1, tzinfo=UTC),
        effective_to=datetime(2018, 12, 31, tzinfo=UTC),
        score=0.95,
    )

    with patch(
        "order_care.agent.tools.search_policies", AsyncMock(return_value=[mock_clause])
    ):
        res = await executor.execute(
            session=session,
            principal=principal,
            tool_name="search_policy",
            arguments={"query": "chính sách hủy đơn", "language": "vi"},
        )

    assert res["status"] == "success"
    assert len(res["clauses"]) == 1
    assert res["clauses"][0]["clause_id"] == "CANC-01"


@pytest.mark.anyio
async def test_tool_check_action_eligibility_creates_quote():
    """Kiểm tra check_action_eligibility tạo đề nghị tạm thời không thực thi tiền."""
    mock_elig = MagicMock()
    mock_elig.status = "eligible"
    mock_elig.amount_centavos = 5000
    mock_elig.model_dump.return_value = {"status": "eligible", "amount_centavos": 5000}

    mock_elig_service = MagicMock()
    mock_elig_service.check_action_eligibility = AsyncMock(return_value=mock_elig)

    mock_quote = MagicMock()
    mock_quote.quote_id = "quo_123"
    mock_quote.order_id = "dev_ord_027"
    mock_quote.action_type = "cancel"
    mock_quote.amount_centavos = 5000
    mock_quote.reason = "Khách đổi ý"
    mock_quote.policy_clause_id = "CANC-01"
    mock_quote.policy_version = "DEMO-1.0"
    mock_quote.confirmation_token = "tok_test_confirmation_12345678"
    mock_quote.expires_at_utc = datetime(2026, 11, 2, 12, 0, 0, tzinfo=UTC)
    mock_quote.status = "issued"
    mock_quote.created_at_utc = datetime(2026, 11, 2, 11, 45, 0, tzinfo=UTC)
    mock_quote.currency = "BRL"

    mock_quotes_service = MagicMock()
    mock_quotes_service.create_quote = AsyncMock(return_value=mock_quote)

    executor = AgentToolExecutor(
        eligibility=mock_elig_service,
        quotes=mock_quotes_service,
    )

    session = AsyncMock()
    principal = _make_principal()

    res = await executor.execute(
        session=session,
        principal=principal,
        tool_name="check_action_eligibility",
        arguments={
            "order_id": "dev_ord_027",
            "action_type": "cancel",
            "reason": "Khách đổi ý",
        },
    )

    assert res["status"] == "success"
    assert res["quote"]["quote_id"] == "quo_123"
    assert res["quote"]["order_id"] == "dev_ord_027"
    assert res["quote"]["action_type"] == "cancel"
    assert res["quote"]["confirmation_token"] == "tok_test_confirmation_12345678"
    assert res["quote"]["requires_customer_confirmation"] is True


@pytest.mark.anyio
async def test_tool_create_action_request_requires_token():
    """Kiểm tra create_action_request bắt buộc có bằng chứng xác nhận hợp lệ."""
    executor = AgentToolExecutor()
    session = AsyncMock()
    principal = _make_principal()

    # Thiếu confirmation_token
    res = await executor.execute(
        session=session,
        principal=principal,
        tool_name="create_action_request",
        arguments={"action_type": "cancel", "confirmation_token": ""},
    )
    assert res["status"] == "error"
    assert res["error_code"] == "ERR_CONFIRMATION_REQUIRED"


@pytest.mark.anyio
async def test_tool_create_support_case():
    """Kiểm tra create_support_case tạo ca hỗ trợ thành công."""
    mock_case = MagicMock()
    mock_case.case_id = "case_999"
    mock_case.order_id = "dev_ord_027"
    mock_case.issue_type = "late_delivery"
    mock_case.status = "open"

    mock_support = MagicMock()
    mock_support.create_support_case = AsyncMock(return_value=mock_case)

    executor = AgentToolExecutor(support=mock_support)
    session = AsyncMock()
    principal = _make_principal()

    res = await executor.execute(
        session=session,
        principal=principal,
        tool_name="create_support_case",
        arguments={
            "order_id": "dev_ord_027",
            "issue_type": "late_delivery",
            "description": "Đơn hàng trễ 5 ngày so với ngày dự kiến.",
        },
    )
    assert res["status"] == "success"
    assert res["case_id"] == "case_999"
    assert res["status_code"] == "open"
