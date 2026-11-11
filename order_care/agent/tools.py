"""Agent tool contracts and executor — PRD §10.1, M2-06."""

from collections.abc import Callable, Coroutine
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.actions.service import ActionService
from order_care.auth.guard import AuthError, ResourceNotFoundError
from order_care.db.models import Principal
from order_care.eligibility.schemas import ActionType, EligibilityInput
from order_care.eligibility.service import EligibilityService
from order_care.llm.types import ToolDefinition
from order_care.orders.service import OrderService
from order_care.policies.schemas import PolicySearchQuery
from order_care.policies.service import search_policies
from order_care.quotes.schemas import QuoteCreateInput, QuoteOutput
from order_care.quotes.service import QuoteService
from order_care.support.schemas import SupportCaseCreateInput
from order_care.support.service import SupportCaseService

TOOLS_YAML_PATH = Path(__file__).resolve().parent / "tools.yaml"


def load_tools_from_yaml(path: Path = TOOLS_YAML_PATH) -> list[ToolDefinition]:
    """Nạp danh sách định nghĩa 7 công cụ tác tử từ tệp cấu hình YAML."""
    if not path.exists():
        msg = f"Tệp cấu hình công cụ không tồn tại: {path}"
        raise FileNotFoundError(msg)

    with open(path, encoding="utf-8") as f:
        config = yaml.safe_load(f)

    tools: list[ToolDefinition] = []
    for item in config.get("tools", []):
        tools.append(
            ToolDefinition(
                name=item["name"],
                description=item["description"],
                parameters=item["parameters"],
            )
        )
    return tools


# 7 công cụ được phép theo PRD §10.1 (FR-04, FR-06, FR-07, FR-09, FR-10, FR-11, FR-16)
AGENT_TOOLS: list[ToolDefinition] = load_tools_from_yaml()
ALLOWED_TOOL_NAMES = {tool.name for tool in AGENT_TOOLS}


class AgentToolExecutor:
    """Bộ thực thi công cụ cho tác tử với gắn danh tính và phân quyền phía máy chủ."""

    def __init__(
        self,
        orders: OrderService | None = None,
        eligibility: EligibilityService | None = None,
        quotes: QuoteService | None = None,
        support: SupportCaseService | None = None,
        actions: ActionService | None = None,
    ):
        self.orders = orders or OrderService()
        self.eligibility = eligibility or EligibilityService()
        self.quotes = quotes or QuoteService()
        self.support = support or SupportCaseService()
        self.actions = actions or ActionService()

        self._dispatch: dict[
            str,
            Callable[..., Coroutine[Any, Any, dict[str, Any]]],
        ] = {
            "list_my_orders": self._exec_list_my_orders,
            "get_order": self._exec_get_order,
            "search_policy": self._exec_search_policy,
            "check_action_eligibility": self._exec_check_action_eligibility,
            "create_support_case": self._exec_create_support_case,
            "create_action_request": self._exec_create_action_request,
            "get_case_status": self._exec_get_case_status,
        }

    async def execute(
        self,
        session: AsyncSession,
        principal: Principal,
        tool_name: str,
        arguments: dict[str, Any],
        business_time: datetime | None = None,
        policy_version: str = "AMAZON-1.0",
    ) -> dict[str, Any]:
        """Thực thi một công cụ được ủy quyền với ràng buộc máy chủ."""
        if tool_name not in ALLOWED_TOOL_NAMES:
            return {
                "status": "error",
                "error_code": "ERR_TOOL_NOT_ALLOWED",
                "message": f"Công cụ '{tool_name}' không nằm trong danh mục 7 công cụ được phép.",
            }

        handler = self._dispatch.get(tool_name)
        if not handler:
            return {
                "status": "error",
                "error_code": "ERR_TOOL_NOT_IMPLEMENTED",
                "message": f"Chưa có cài đặt cho công cụ '{tool_name}'.",
            }

        try:
            return await handler(
                session=session,
                principal=principal,
                arguments=arguments,
                business_time=business_time,
                policy_version=policy_version,
            )
        except HTTPException as exc:
            return {
                "status": "error",
                "error_code": f"HTTP_{exc.status_code}",
                "message": str(exc.detail),
            }
        except (AuthError, ResourceNotFoundError) as exc:
            return {
                "status": "error",
                "error_code": "ERR_PERMISSION_OR_NOT_FOUND",
                "message": str(exc),
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "status": "error",
                "error_code": "ERR_INTERNAL_TOOL_ERROR",
                "message": f"Lỗi thực thi công cụ: {exc}",
            }

    async def _exec_list_my_orders(
        self,
        session: AsyncSession,
        principal: Principal,
        arguments: dict[str, Any],
        **_: Any,
    ) -> dict[str, Any]:
        limit = min(int(arguments.get("limit", 10)), 50)
        after = arguments.get("after")
        page = await self.orders.list_orders(
            session, principal, limit=limit, after=after
        )
        return {
            "status": "success",
            "orders": [o.model_dump(mode="json") for o in page.orders],
            "next_cursor": page.next_cursor,
        }

    async def _exec_get_order(
        self,
        session: AsyncSession,
        principal: Principal,
        arguments: dict[str, Any],
        **_: Any,
    ) -> dict[str, Any]:
        order_id = arguments.get("order_id", "").strip()
        if not order_id:
            return {
                "status": "error",
                "error_code": "ERR_INVALID_ARGUMENT",
                "message": "Thiếu mã đơn hàng.",
            }
        order_out = await self.orders.get_order(session, principal, order_id)
        return {
            "status": "success",
            "order": order_out.model_dump(mode="json"),
        }

    async def _exec_search_policy(
        self,
        session: AsyncSession,
        principal: Principal,
        arguments: dict[str, Any],
        business_time: datetime | None = None,
        policy_version: str = "AMAZON-1.0",
        **_: Any,
    ) -> dict[str, Any]:
        query_text = arguments.get("query", "").strip()
        topic = arguments.get("topic")
        language = arguments.get("language", "vi")
        query = PolicySearchQuery(
            query=query_text,
            topic=topic,
            language=language,
            version=policy_version,
            business_time=business_time,
            limit=5,
        )
        clauses = await search_policies(session, query)
        return {
            "status": "success",
            "clauses": [c.model_dump(mode="json") for c in clauses],
        }

    async def _exec_check_action_eligibility(
        self,
        session: AsyncSession,
        principal: Principal,
        arguments: dict[str, Any],
        **_: Any,
    ) -> dict[str, Any]:
        order_id = arguments.get("order_id", "").strip()
        action_type_raw = arguments.get("action_type", "").strip()
        reason = arguments.get("reason", "").strip()
        if not order_id or not action_type_raw or not reason:
            return {
                "status": "error",
                "error_code": "ERR_INVALID_ARGUMENT",
                "message": "Cần cung cấp đầy đủ order_id, action_type và reason.",
            }

        action_type: ActionType = "cancel" if action_type_raw == "cancel" else "refund"
        elig = await self.eligibility.check_action_eligibility(
            session=session,
            principal=principal,
            order_id=order_id,
            payload=EligibilityInput(action_type=action_type),
        )

        quote_info = None
        if elig.status == "eligible":
            quote = await self.quotes.create_quote(
                session=session,
                principal=principal,
                order_id=order_id,
                payload=QuoteCreateInput(
                    action_type=action_type,
                    reason=reason,
                ),
            )
            try:
                quote_info = QuoteOutput.model_validate(quote).model_dump(mode="json")
            except Exception:
                expires_at_val = (
                    quote.expires_at_utc
                    if hasattr(quote, "expires_at_utc")
                    else getattr(quote, "expires_at", None)
                )
                quote_info = {
                    "quote_id": getattr(quote, "quote_id", ""),
                    "order_id": getattr(quote, "order_id", order_id),
                    "action_type": getattr(quote, "action_type", action_type),
                    "amount_centavos": getattr(quote, "amount_centavos", 0),
                    "reason": getattr(quote, "reason", reason),
                    "policy_clause_id": getattr(quote, "policy_clause_id", ""),
                    "policy_version": getattr(quote, "policy_version", ""),
                    "confirmation_token": getattr(quote, "confirmation_token", ""),
                    "expires_at_utc": expires_at_val.isoformat()
                    if expires_at_val
                    else "",
                    "status": getattr(quote, "status", "issued"),
                }
            quote_info["expires_at"] = quote_info.get("expires_at_utc") or ""
            quote_info["currency"] = "BRL"
            quote_info["requires_customer_confirmation"] = True

        return {
            "status": "success",
            "eligibility": elig.model_dump(mode="json"),
            "quote": quote_info,
        }

    async def _exec_create_support_case(
        self,
        session: AsyncSession,
        principal: Principal,
        arguments: dict[str, Any],
        **_: Any,
    ) -> dict[str, Any]:
        order_id = arguments.get("order_id", "").strip()
        issue_type = arguments.get("issue_type", "").strip()
        desc = arguments.get("description", "").strip()
        if not order_id or not issue_type or not desc:
            return {
                "status": "error",
                "error_code": "ERR_INVALID_ARGUMENT",
                "message": "Cần cung cấp order_id, issue_type và description.",
            }

        case = await self.support.create_support_case(
            session=session,
            principal=principal,
            order_id=order_id,
            payload=SupportCaseCreateInput(
                issue_type=issue_type,
                notes=desc,
            ),
        )
        return {
            "status": "success",
            "case_id": case.case_id,
            "order_id": case.order_id,
            "issue_type": case.issue_type,
            "status_code": case.status,
        }

    async def _exec_create_action_request(
        self,
        session: AsyncSession,
        principal: Principal,
        arguments: dict[str, Any],
        **_: Any,
    ) -> dict[str, Any]:
        action_type = arguments.get("action_type", "").strip()
        token = arguments.get("confirmation_token", "").strip()
        if not token:
            return {
                "status": "error",
                "error_code": "ERR_CONFIRMATION_REQUIRED",
                "message": "Thao tác nhạy cảm yêu cầu bằng chứng xác nhận hợp lệ từ giao diện của khách hàng.",
            }

        if action_type == "cancel":
            req = await self.actions.create_cancel_request(
                session=session,
                principal=principal,
                confirmation_token=token,
            )
        elif action_type == "refund":
            req = await self.actions.create_refund_request(
                session=session,
                principal=principal,
                confirmation_token=token,
            )
        else:
            return {
                "status": "error",
                "error_code": "ERR_INVALID_ACTION_TYPE",
                "message": f"Loại thao tác không hợp lệ: {action_type}.",
            }

        return {
            "status": "success",
            "request_id": req.request_id,
            "order_id": req.order_id,
            "action_type": req.action_type,
            "status_code": req.status,
            "amount_centavos": req.amount_centavos,
        }

    async def _exec_get_case_status(
        self,
        session: AsyncSession,
        principal: Principal,
        arguments: dict[str, Any],
        **_: Any,
    ) -> dict[str, Any]:
        case_id = arguments.get("case_id", "").strip()
        if not case_id:
            return {
                "status": "error",
                "error_code": "ERR_INVALID_ARGUMENT",
                "message": "Thiếu mã hồ sơ.",
            }

        if case_id.startswith("case_"):
            case = await self.support.get_support_case(session, principal, case_id)
            return {
                "status": "success",
                "type": "support_case",
                "case_id": case.case_id,
                "order_id": case.order_id,
                "status_code": case.status,
                "created_at": case.created_at_utc.isoformat(),
            }

        if case_id.startswith("req_"):
            req = await self.actions.get_action_request(session, principal, case_id)
            return {
                "status": "success",
                "type": "action_request",
                "request_id": req.request_id,
                "order_id": req.order_id,
                "status_code": req.status,
                "amount_centavos": req.amount_centavos,
            }

        try:
            case = await self.support.get_support_case(session, principal, case_id)
            return {
                "status": "success",
                "type": "support_case",
                "case_id": case.case_id,
                "order_id": case.order_id,
                "status_code": case.status,
            }
        except (ResourceNotFoundError, HTTPException):
            pass

        req = await self.actions.get_action_request(session, principal, case_id)
        return {
            "status": "success",
            "type": "action_request",
            "request_id": req.request_id,
            "order_id": req.order_id,
            "status_code": req.status,
        }
