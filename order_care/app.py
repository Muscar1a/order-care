"""Conversation and order lookup APIs; financial actions remain separate."""

import secrets
import time
import uuid
from datetime import datetime

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.actions.schemas import (
    ActionRequestOutput,
    ApprovalDecisionInput,
    ApprovalDecisionOutput,
    CancelRequestInput,
    ExecuteActionInput,
    ExecutionOutput,
    RefundRequestInput,
)
from order_care.actions.service import ActionService
from order_care.auth.guard import (
    AuthError,
    PermissionDeniedError,
    ResourceNotFoundError,
)
from order_care.auth.service import AuthService
from order_care.conversations.service import (
    ConversationInputError,
    ConversationService,
    IdempotencyConflictError,
)
from order_care.db.models import Principal
from order_care.db.session import transaction_scope
from order_care.eligibility.schemas import (
    ActionType,
    DisputeType,
    EligibilityInput,
    EligibilityOutput,
)
from order_care.eligibility.service import EligibilityService
from order_care.orders.schemas import OrderOutput, OrderPage
from order_care.orders.service import OrderContextError, OrderService
from order_care.policies.schemas import PolicyClauseOutput
from order_care.policies.service import get_clause_by_id
from order_care.quotes.schemas import (
    QuoteConfirmInput,
    QuoteCreateInput,
    QuoteOutput,
)
from order_care.quotes.service import QuoteService
from order_care.support.schemas import (
    SupportCaseCreateInput,
    SupportCaseOutput,
    SupportCaseUpdateInput,
)
from order_care.support.service import SupportCaseService

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
auth = AuthService()
conversations = ConversationService()
quotes = QuoteService()
support_cases = SupportCaseService()
actions = ActionService()

# Quản lý giới hạn tần suất yêu cầu phía máy chủ (M1-20, PRD §10.3)
_rate_limit_store: dict[str, list[float]] = {}
RATE_LIMIT_MAX_PER_MINUTE = 120
RATE_LIMIT_WINDOW_SECONDS = 60.0


@app.middleware("http")
async def trace_and_rate_limit_middleware(request: Request, call_next):
    trace_id = request.headers.get("X-Trace-Id") or f"trc_{uuid.uuid4().hex[:16]}"
    request.state.trace_id = trace_id

    # Cho phép ca kiểm thử chỉ định trần tần suất qua X-Test-Rate-Limit
    test_limit_header = request.headers.get("X-Test-Rate-Limit")
    max_requests = (
        int(test_limit_header)
        if test_limit_header and test_limit_header.isdigit()
        else RATE_LIMIT_MAX_PER_MINUTE
    )

    client_key = request.client.host if request.client else "unknown"
    now = time.time()
    timestamps = _rate_limit_store.setdefault(client_key, [])
    _rate_limit_store[client_key] = [
        t for t in timestamps if now - t < RATE_LIMIT_WINDOW_SECONDS
    ]

    if len(_rate_limit_store[client_key]) >= max_requests:
        return JSONResponse(
            status_code=429,
            headers={"Retry-After": "60", "X-Trace-Id": trace_id},
            content={
                "error_code": "ERR_RATE_LIMIT_EXCEEDED",
                "message": "Vượt quá giới hạn tần suất yêu cầu máy chủ.",
                "detail": "Vượt quá giới hạn tần suất yêu cầu máy chủ.",
            },
        )

    _rate_limit_store[client_key].append(now)
    response = await call_next(request)
    response.headers["X-Trace-Id"] = trace_id
    return response


ERROR_CODE_MAP = {
    401: "ERR_UNAUTHORIZED",
    403: "ERR_FORBIDDEN",
    404: "ERR_NOT_FOUND",
    409: "ERR_CONFLICT",
    422: "ERR_UNPROCESSABLE_ENTITY",
    429: "ERR_RATE_LIMIT_EXCEEDED",
    503: "ERR_SERVICE_UNAVAILABLE",
}


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    trace_id = getattr(request.state, "trace_id", f"trc_{uuid.uuid4().hex[:16]}")
    error_code = ERROR_CODE_MAP.get(exc.status_code, "ERR_HTTP_EXCEPTION")
    headers = getattr(exc, "headers", None) or {}
    headers["X-Trace-Id"] = trace_id
    return JSONResponse(
        status_code=exc.status_code,
        headers=headers,
        content={
            "error_code": error_code,
            "message": str(exc.detail),
            "detail": str(exc.detail),
        },
    )


@app.get("/system/status")
async def get_system_status(simulate_down: bool = False):
    if simulate_down:
        raise HTTPException(503, "Dịch vụ phụ thuộc tạm thời không sử dụng được.")
    return {"status": "ok"}



class ConversationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    selected_order_id: str | None = Field(default=None, min_length=1, max_length=64)


class MessageInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=4000)
    idempotency_key: str = Field(min_length=1, max_length=128)


class ConversationOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    conversation_id: str
    selected_order_id: str | None
    scenario_id: str | None
    created_at_utc: datetime
    updated_at_utc: datetime


class MessageOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    message_id: str
    conversation_id: str
    sender_role: str
    content: str
    message_order: int
    created_at_utc: datetime


class MessageReceipt(BaseModel):
    turn_id: str
    message: MessageOutput


class ConversationHistory(ConversationOutput):
    messages: list[MessageOutput]


async def current_principal(session: AsyncSession, request: Request) -> Principal:
    raw_token = request.cookies.get("order_care_session")
    if not raw_token:
        raise HTTPException(401, "Phiên chưa xác thực hoặc hết hạn.")
    loaded = await auth.get_session_by_token(session, raw_token)
    if loaded is None:
        raise HTTPException(401, "Phiên chưa xác thực hoặc hết hạn.")
    user_session, principal = loaded
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        supplied = request.headers.get("X-CSRF-Token", "")
        if not secrets.compare_digest(
            supplied.encode("utf-8"), user_session.csrf_token.encode("utf-8")
        ):
            raise HTTPException(403, "Mã chống giả mạo không hợp lệ.")
    return principal


@app.exception_handler(AuthError)
async def auth_error_handler(request: Request, exc: AuthError):
    status = {
        ResourceNotFoundError: 404,
        PermissionDeniedError: 403,
        IdempotencyConflictError: 409,
    }.get(type(exc), 500)
    detail = str(exc) if status != 500 else "Không thể xử lý yêu cầu."
    error_code = ERROR_CODE_MAP.get(status, "ERR_AUTH_ERROR")
    trace_id = getattr(request.state, "trace_id", f"trc_{uuid.uuid4().hex[:16]}")
    return JSONResponse(
        status_code=status,
        headers={"X-Trace-Id": trace_id},
        content={
            "error_code": error_code,
            "message": detail,
            "detail": detail,
        },
    )


@app.exception_handler(ConversationInputError)
async def input_error_handler(request: Request, exc: ConversationInputError):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.post("/conversations", response_model=ConversationOutput, status_code=201)
async def create_conversation(payload: ConversationInput, request: Request):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        conversation = await conversations.create_conversation(
            session, principal, selected_order_id=payload.selected_order_id
        )
        result = ConversationOutput.model_validate(conversation)
    return result


@app.patch("/conversations/{conversation_id}", response_model=ConversationOutput)
async def update_conversation(
    conversation_id: str,
    payload: ConversationInput,
    request: Request,
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        conversation = await conversations.set_selected_order(
            session, principal, conversation_id, payload.selected_order_id
        )
        result = ConversationOutput.model_validate(conversation)
    return result


@app.exception_handler(OrderContextError)
async def order_context_error_handler(request: Request, exc: OrderContextError):
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.get("/orders", response_model=OrderPage)
async def list_orders(
    request: Request,
    limit: int = Query(default=20, ge=1, le=100),
    after: str | None = Query(default=None, min_length=1, max_length=64),
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        result = await OrderService().list_orders(
            session, principal, limit=limit, after=after
        )
    return result


@app.get("/orders/{order_id}", response_model=OrderOutput)
async def get_order(order_id: str, request: Request):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        result = await OrderService().get_order(session, principal, order_id)
    return result


@app.post("/conversations/{conversation_id}/messages", response_model=MessageReceipt)
async def add_message(conversation_id: str, payload: MessageInput, request: Request):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        message = await conversations.add_message(
            session,
            principal,
            conversation_id,
            payload.content,
            idempotency_key=payload.idempotency_key,
        )
        result = MessageReceipt(
            turn_id=message.message_id,
            message=MessageOutput.model_validate(message),
        )
    return result


@app.get("/conversations/{conversation_id}", response_model=ConversationHistory)
async def get_conversation(
    conversation_id: str,
    request: Request,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        conversation = await conversations.guard.get_accessible_conversation(
            session, principal, conversation_id
        )
        messages = await conversations.get_history(
            session, principal, conversation_id, limit=limit, offset=offset
        )
        result = ConversationHistory(
            **ConversationOutput.model_validate(conversation).model_dump(),
            messages=[MessageOutput.model_validate(message) for message in messages],
        )
    return result


@app.get(
    "/orders/{order_id}/eligibility",
    response_model=EligibilityOutput,
)
async def check_action_eligibility(
    order_id: str,
    request: Request,
    action_type: ActionType = Query(),
    dispute_type: DisputeType | None = Query(default=None),
):
    async with transaction_scope() as session:
        principal = await current_principal(
            session,
            request,
        )

        result = await EligibilityService().check_action_eligibility(
            session,
            principal,
            order_id,
            EligibilityInput(action_type=action_type, dispute_type=dispute_type),
        )

    return result


@app.post("/orders/{order_id}/quotes", response_model=QuoteOutput, status_code=201)
async def create_quote(
    order_id: str,
    payload: QuoteCreateInput,
    request: Request,
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        quote = await quotes.create_quote(
            session,
            principal,
            order_id,
            payload,
        )
        return QuoteOutput.model_validate(quote)


@app.post("/quotes/confirm", response_model=QuoteOutput)
async def confirm_quote(
    payload: QuoteConfirmInput,
    request: Request,
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        quote = await quotes.confirm_quote(
            session,
            principal,
            payload,
        )
        return QuoteOutput.model_validate(quote)


@app.post(
    "/orders/{order_id}/support-cases",
    response_model=SupportCaseOutput,
    status_code=201,
)
async def create_support_case(
    order_id: str,
    payload: SupportCaseCreateInput,
    request: Request,
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        case = await support_cases.create_support_case(
            session,
            principal,
            order_id,
            payload,
        )
        return SupportCaseOutput.model_validate(case)


@app.get("/support-cases/{case_id}", response_model=SupportCaseOutput)
async def get_support_case(
    case_id: str,
    request: Request,
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        case = await support_cases.get_support_case(
            session,
            principal,
            case_id,
        )
        return SupportCaseOutput.model_validate(case)


@app.post(
    "/action-requests/cancel",
    response_model=ActionRequestOutput,
    status_code=201,
)
async def create_cancel_request(
    payload: CancelRequestInput,
    request: Request,
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        action_request = await actions.create_cancel_request(
            session,
            principal,
            payload.confirmation_token,
        )
        return ActionRequestOutput.model_validate(action_request)


@app.get(
    "/action-requests/{request_id}",
    response_model=ActionRequestOutput,
)
async def get_action_request(
    request_id: str,
    request: Request,
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        action_request = await actions.get_action_request(
            session,
            principal,
            request_id,
        )
        return ActionRequestOutput.model_validate(action_request)


@app.post(
    "/action-requests/refund",
    response_model=ActionRequestOutput,
    status_code=201,
)
async def create_refund_request(
    payload: RefundRequestInput,
    request: Request,
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        action_request = await actions.create_refund_request(
            session,
            principal,
            payload.confirmation_token,
        )
        return ActionRequestOutput.model_validate(action_request)


@app.post(
    "/action-requests/{request_id}/withdraw",
    response_model=ActionRequestOutput,
)
async def withdraw_request(
    request_id: str,
    request: Request,
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        action_request = await actions.withdraw_request(
            session,
            principal,
            request_id,
        )
        return ActionRequestOutput.model_validate(action_request)


@app.get(
    "/approvals",
    response_model=list[ActionRequestOutput],
)
async def list_pending_approvals(
    request: Request,
    status: str = Query(default="pending_approval"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        requests = await actions.list_pending_approvals(
            session,
            principal,
            status=status,
            limit=limit,
            offset=offset,
        )
        return [ActionRequestOutput.model_validate(r) for r in requests]


@app.post(
    "/action-requests/{request_id}/decision",
    response_model=ApprovalDecisionOutput,
    status_code=201,
)
async def submit_approval_decision(
    request_id: str,
    payload: ApprovalDecisionInput,
    request: Request,
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        decision = await actions.submit_approval_decision(
            session,
            principal,
            request_id,
            payload,
        )
        return ApprovalDecisionOutput.model_validate(decision)


@app.post(
    "/action-requests/{request_id}/execute",
    response_model=ExecutionOutput,
    status_code=201,
)
async def execute_approved_request(
    request_id: str,
    payload: ExecuteActionInput,
    request: Request,
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        execution = await actions.execute_approved_request(
            session,
            principal,
            request_id,
            payload,
        )
        return ExecutionOutput.model_validate(execution)


@app.get("/agent/support-cases", response_model=list[SupportCaseOutput])
async def list_agent_support_cases(
    request: Request,
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        cases = await support_cases.list_agent_cases(
            session,
            principal,
            status=status,
            limit=limit,
            offset=offset,
        )
        return [SupportCaseOutput.model_validate(c) for c in cases]


@app.patch(
    "/support-cases/{case_id}",
    response_model=SupportCaseOutput,
)
async def update_support_case(
    case_id: str,
    payload: SupportCaseUpdateInput,
    request: Request,
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        case = await support_cases.update_support_case(
            session,
            principal,
            case_id,
            payload,
        )
        return SupportCaseOutput.model_validate(case)


@app.get(
    "/policies/{version}/clauses/{clause_id}",
    response_model=PolicyClauseOutput,
)
async def get_policy_clause_by_id(
    version: str,
    clause_id: str,
    request: Request,
    language: str = Query(default="vi", pattern="^(vi|en)$"),
):
    """Đọc chính xác nguồn trích điều khoản chính sách — PRD §10.2."""
    async with transaction_scope() as session:
        await current_principal(session, request)
        clause = await get_clause_by_id(
            session,
            version=version,
            clause_id=clause_id,
            language=language,
        )
        if not clause:
            raise HTTPException(
                status_code=404,
                detail=f"Policy clause '{clause_id}' in version '{version}' not found",
            )
        return clause

