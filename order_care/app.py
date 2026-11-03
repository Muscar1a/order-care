"""Conversation and order lookup APIs; financial actions remain separate."""

import secrets
import time
import uuid
from datetime import datetime
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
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
from order_care.agent import AgentOrchestrator
from order_care.auth.guard import (
    AuthError,
    PermissionDeniedError,
    ResourceNotFoundError,
)
from order_care.auth.service import AuthService
from order_care.catalog import (
    CheckoutInput,
    CheckoutOutput,
    ProductCatalogOutput,
    catalog_service,
)
from order_care.conversations.service import (
    ConversationInputError,
    ConversationService,
    IdempotencyConflictError,
)
from order_care.db.models import Message, Principal, utc_now
from order_care.db.session import transaction_scope
from order_care.eligibility.schemas import (
    ActionType,
    DisputeType,
    EligibilityInput,
    EligibilityOutput,
)
from order_care.eligibility.service import EligibilityService
from order_care.llm.types import LLMError, RateLimitExceededError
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Trace-Id", "X-CSRF-Token"],
)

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


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class AuthMeOutput(BaseModel):
    principal_id: str
    username: str
    role: str
    full_name: str
    customer_id_mapping: str | None
    csrf_token: str


DEMO_PASSWORD_DEFAULT = "DemoPassword@2026!"

DEMO_ACCOUNTS_PRESETS = [
    {
        "principal_id": "princ_cust_01",
        "username": "customer_1",
        "role": "customer",
        "full_name": "Ana Silva (Customer)",
        "customer_id_mapping": "cust_olist_1",
        "description": "Tra cứu đơn hàng, tương tác trợ lý AI, yêu cầu hủy đơn và hoàn tiền.",
    },
    {
        "principal_id": "princ_cust_02",
        "username": "customer_2",
        "role": "customer",
        "full_name": "Carlos Souza (Customer)",
        "customer_id_mapping": "cust_olist_2",
        "description": "Đơn hàng đang xử lý (processing), đủ điều kiện hủy đơn.",
    },
    {
        "principal_id": "princ_agent_01",
        "username": "agent_1",
        "role": "support_agent",
        "full_name": "Thiago Santos (Support Agent)",
        "customer_id_mapping": None,
        "description": "Xem danh sách hồ sơ khiếu nại, lịch sử trao đổi, ghi chú và tiếp nhận ca.",
    },
    {
        "principal_id": "princ_approver_01",
        "username": "approver_1",
        "role": "approver",
        "full_name": "Patricia Oliveira (Financial Approver)",
        "customer_id_mapping": None,
        "description": "Thẩm định yêu cầu tài chính nhạy cảm, đối chiếu bằng chứng với chính sách và duyệt.",
    },
]


@app.get("/auth/demo-accounts")
async def list_demo_accounts():
    """Danh sách tài khoản demo phục vụ đánh giá và trình diễn portfolio — M3-01."""
    return [
        {
            "principal_id": acc["principal_id"],
            "username": acc["username"],
            "password": DEMO_PASSWORD_DEFAULT,
            "role": acc["role"],
            "full_name": acc["full_name"],
            "description": acc["description"],
        }
        for acc in DEMO_ACCOUNTS_PRESETS
    ]


@app.post("/auth/login", response_model=AuthMeOutput)
async def login(payload: LoginInput, response: Response):
    """Đăng nhập và thiết lập phiên HttpOnly cookie kèm mã CSRF — M3-01."""
    async with transaction_scope() as session:
        principal = await auth.authenticate(session, payload.username, payload.password)
        if principal is None:
            # Tự động nạp tài khoản demo nếu khớp mật khẩu mặc định
            matched_preset = next(
                (p for p in DEMO_ACCOUNTS_PRESETS if p["username"] == payload.username),
                None,
            )
            if matched_preset and payload.password == DEMO_PASSWORD_DEFAULT:
                stmt = select(Principal).where(Principal.username == payload.username)
                existing = (await session.execute(stmt)).scalar_one_or_none()
                if existing:
                    principal = existing
                else:
                    principal = Principal(
                        principal_id=matched_preset["principal_id"],
                        username=matched_preset["username"],
                        password_hash=auth.hash_password(payload.password),
                        role=matched_preset["role"],
                        full_name=matched_preset["full_name"],
                        customer_id_mapping=matched_preset["customer_id_mapping"],
                        created_at_utc=utc_now(),
                    )
                    session.add(principal)
                    await session.flush()
            else:
                raise HTTPException(401, "Tên đăng nhập hoặc mật khẩu không chính xác.")

        user_session, raw_token = await auth.create_session(
            session, principal.principal_id
        )
        response.set_cookie(
            key="order_care_session",
            value=raw_token,
            httponly=True,
            samesite="lax",
            max_age=86400,
            secure=False,
        )
        response.headers["X-CSRF-Token"] = user_session.csrf_token

        return AuthMeOutput(
            principal_id=principal.principal_id,
            username=principal.username,
            role=principal.role,
            full_name=principal.full_name,
            customer_id_mapping=principal.customer_id_mapping,
            csrf_token=user_session.csrf_token,
        )


@app.post("/auth/logout")
async def logout(request: Request, response: Response):
    """Thu hồi phiên làm việc và xóa cookie — M3-01."""
    raw_token = request.cookies.get("order_care_session")
    if raw_token:
        async with transaction_scope() as session:
            await auth.revoke_session(session, raw_token)
    response.delete_cookie(key="order_care_session")
    return {"status": "success", "message": "Đã đăng xuất thành công."}


@app.get("/auth/me", response_model=AuthMeOutput)
async def get_current_user_profile(request: Request):
    """Lấy thông tin người dùng đang đăng nhập và mã CSRF — M3-01."""
    raw_token = request.cookies.get("order_care_session")
    if not raw_token:
        raise HTTPException(401, "Chưa đăng nhập.")
    async with transaction_scope() as session:
        loaded = await auth.get_session_by_token(session, raw_token)
        if not loaded:
            raise HTTPException(401, "Phiên không hợp lệ hoặc đã hết hạn.")
        user_session, principal = loaded
        return AuthMeOutput(
            principal_id=principal.principal_id,
            username=principal.username,
            role=principal.role,
            full_name=principal.full_name,
            customer_id_mapping=principal.customer_id_mapping,
            csrf_token=user_session.csrf_token,
        )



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


@app.exception_handler(LLMError)
async def llm_error_handler(request: Request, exc: LLMError):
    status = 429 if isinstance(exc, RateLimitExceededError) else 503
    trace_id = getattr(request.state, "trace_id", f"trc_{uuid.uuid4().hex[:16]}")
    return JSONResponse(
        status_code=status,
        headers={"X-Trace-Id": trace_id},
        content={
            "error_code": exc.code.upper(),
            "message": exc.message,
            "detail": str(exc),
        },
    )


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


@app.get("/products", response_model=ProductCatalogOutput)
async def list_products(
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: str | None = Query(default=None),
):
    return catalog_service.get_catalog(category=category, search=search, sort_by=sort_by)


@app.post("/customer/checkout", response_model=CheckoutOutput, status_code=201)
async def customer_checkout(payload: CheckoutInput, request: Request):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        return await catalog_service.checkout(session, principal, payload)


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


class ChatMessageInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=4000)
    idempotency_key: str = Field(min_length=1, max_length=128)
    scenario_id: str | None = None
    system_prompt: str | None = None


class ChatTurnOutput(BaseModel):
    conversation_id: str
    user_message: MessageOutput
    assistant_message: MessageOutput
    trace_id: str
    audit: dict[str, Any]
    tool_calls_made: list[dict[str, Any]]
    clarification_prompt: str | None
    grounding_warning: str | None
    thought: str | None = None


@app.post("/conversations/{conversation_id}/chat", response_model=ChatTurnOutput)
async def chat_with_agent(
    conversation_id: str,
    payload: ChatMessageInput,
    request: Request,
):
    """Tương tác trực tiếp với tác tử ReAct và lưu trữ thông điệp hai chiều — M3-02."""
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        if principal.role != "customer":
            raise HTTPException(403, "Chỉ khách hàng mới có quyền trò chuyện với tác tử.")

        cust_msg = await conversations.add_message(
            session,
            principal,
            conversation_id,
            payload.content,
            idempotency_key=payload.idempotency_key,
        )

        orchestrator = AgentOrchestrator()
        turn_result = await orchestrator.run_turn(
            session=session,
            principal=principal,
            conversation_id=conversation_id,
            user_message=payload.content,
            scenario_id=payload.scenario_id,
            trace_id=getattr(request.state, "trace_id", None),
            system_prompt=payload.system_prompt,
        )

        current_max = await session.scalar(
            select(func.coalesce(func.max(Message.message_order), 0)).where(
                Message.conversation_id == conversation_id
            )
        )
        asst_msg_id = f"msg_{secrets.token_hex(16)}"
        asst_msg = Message(
            message_id=asst_msg_id,
            conversation_id=conversation_id,
            sender_role="assistant",
            sender_id="system_agent",
            content=turn_result.content,
            message_order=(current_max or 0) + 1,
            created_at_utc=utc_now(),
        )
        session.add(asst_msg)
        await session.flush()

        return ChatTurnOutput(
            conversation_id=conversation_id,
            user_message=MessageOutput.model_validate(cust_msg),
            assistant_message=MessageOutput.model_validate(asst_msg),
            trace_id=turn_result.trace_id,
            audit=turn_result.audit.to_safe_dict(),
            tool_calls_made=turn_result.tool_calls_made,
            clarification_prompt=turn_result.clarification_prompt,
            grounding_warning=turn_result.grounding_warning,
            thought=turn_result.thought,
        )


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

@app.get('/customer/support-cases', response_model=list[SupportCaseOutput])
async def list_customer_support_cases(
    request: Request,
    limit: int = Query(default=50, ge=1, le=100),
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        cases = await support_cases.list_customer_cases(session, principal, limit=limit)
        return [SupportCaseOutput.model_validate(c) for c in cases]


@app.get('/customer/action-requests', response_model=list[ActionRequestOutput])
async def list_customer_action_requests(
    request: Request,
    limit: int = Query(default=50, ge=1, le=100),
):
    async with transaction_scope() as session:
        principal = await current_principal(session, request)
        reqs = await actions.list_customer_requests(session, principal, limit=limit)
        return [ActionRequestOutput.model_validate(r) for r in reqs]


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

