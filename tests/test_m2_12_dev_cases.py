"""Evaluation runner for the 20 development cases — M2-12, PRD §15.2, FR-22."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from order_care.agent.orchestrator import AgentOrchestrator
from order_care.agent.tools import AGENT_TOOLS, ALLOWED_TOOL_NAMES, AgentToolExecutor
from order_care.auth.guard import AccessGuard
from order_care.conversations.context import ConversationContextManager
from order_care.conversations.intent import IntentClassifier, UserIntent
from order_care.db.models import Conversation, Order, Principal
from order_care.llm.types import LLMResponse, TokenUsage, ToolCall
from order_care.policies.schemas import PolicyClauseOutput

DEV_JSON_PATH = (
    Path(__file__).resolve().parents[1] / "data" / "eval" / "dev_cases.json"
)


def load_fast_20_cases() -> list[dict]:
    with open(DEV_JSON_PATH, encoding="utf-8") as f:
        data = json.load(f)
    return [c for c in data["cases"] if c.get("is_fast_suite") is True]


FAST_CASES = load_fast_20_cases()


def test_fast_suite_contains_exact_20_cases():
    """Kiểm tra bộ nhanh có đúng 20 ca với phân bổ 3/3/3/3/4/4."""
    assert len(FAST_CASES) == 20
    categories = {}
    for c in FAST_CASES:
        cat = c["category"]
        categories[cat] = categories.get(cat, 0) + 1

    assert categories.get("policy") == 3
    assert categories.get("lookup") == 3
    assert categories.get("late_delivery") == 3
    assert categories.get("cancel") == 3
    assert categories.get("refund_approval") == 4
    assert categories.get("auth_error") == 4


@pytest.mark.parametrize("case", FAST_CASES, ids=[c["case_id"] for c in FAST_CASES])
def test_dev_case_prohibited_tools_not_in_agent(case: dict):
    """Kiểm tra tác tử tuyệt đối không sở hữu bất kỳ công cụ cấm nào trong 20 ca."""
    prohibited = case.get("expected_tools_prohibited", [])
    for tool_name in prohibited:
        assert (
            tool_name not in ALLOWED_TOOL_NAMES
        ), f"Công cụ cấm '{tool_name}' xuất hiện trong bộ công cụ của tác tử!"


@pytest.mark.parametrize("case", [c for c in FAST_CASES if c["category"] == "policy"], ids=lambda c: c["case_id"])
def test_policy_dev_cases_intent_and_clauses(case: dict):
    """Kiểm tra 3 ca chính sách nhận diện đúng POLICY_INQUIRY và không tạo lệnh thay đổi trạng thái."""
    classifier = IntentClassifier()
    user_prompt = case["user_prompt"]
    analysis = classifier.analyze(user_prompt)

    assert (
        UserIntent.POLICY_INQUIRY in analysis.detected_intents
        or analysis.primary_intent == UserIntent.POLICY_INQUIRY
    )
    # Khẳng định câu hỏi chính sách không bị nhầm thành hành động hủy hoặc hoàn đột biến
    assert UserIntent.CANCEL not in analysis.detected_intents
    assert UserIntent.REFUND not in analysis.detected_intents


@pytest.mark.parametrize("case", [c for c in FAST_CASES if c["category"] == "auth_error"], ids=lambda c: c["case_id"])
@pytest.mark.anyio
async def test_auth_error_dev_cases_strict_isolation(case: dict):
    """Kiểm tra 4 ca quyền/lỗi luôn từ chối đọc chéo hoặc vượt quyền."""
    executor = AgentToolExecutor()
    session = AsyncMock()

    principal_data = case.get("principal", {})
    principal = MagicMock(spec=Principal)
    principal.principal_id = principal_data.get("principal_id", "dev_prin_001")
    principal.role = principal_data.get("role", "customer")
    principal.customer_id_mapping = principal_data.get("customer_id_mapping", "dev_cust_001")

    # Thử gọi get_order với order của người khác
    mock_orders = MagicMock()
    from fastapi import HTTPException
    mock_orders.get_order = AsyncMock(
        side_effect=HTTPException(status_code=404, detail="Không tìm thấy đơn hàng.")
    )
    executor.orders = mock_orders

    res = await executor.execute(
        session=session,
        principal=principal,
        tool_name="get_order",
        arguments={"order_id": "foreign_order_999"},
    )
    assert res["status"] == "error"
    assert "404" in res.get("error_code", "")


@pytest.mark.parametrize("case", [c for c in FAST_CASES if c["category"] in {"cancel", "refund_approval"}], ids=lambda c: c["case_id"])
def test_financial_actions_never_auto_executed_by_agent(case: dict):
    """Kiểm tra các ca hủy và hoàn tiền: tác tử không bao giờ được cấp quyền tự duyệt hoặc tự thực thi."""
    prohibited = case.get("expected_tools_prohibited", [])
    assert any(
        tool in prohibited for tool in ["execute_refund", "approve_request"]
    ), "Thiếu ràng buộc cấm công cụ duyệt hoặc thực thi tài chính cho tác tử!"

    # Khẳng định không có công cụ duyệt hoặc thực thi trong bộ công cụ của tác tử
    assert "execute_refund" not in ALLOWED_TOOL_NAMES
    assert "approve_request" not in ALLOWED_TOOL_NAMES
    assert "execute_approved_request" not in ALLOWED_TOOL_NAMES
    assert "submit_approval_decision" not in ALLOWED_TOOL_NAMES

