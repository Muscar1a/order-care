from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.db.models import (
    ActionRequest,
    Conversation,
    Order,
    Principal,
    SupportCase,
)


class AuthError(Exception):
    pass


class ResourceNotFoundError(AuthError):
    pass


class PermissionDeniedError(AuthError):
    pass


class AccessGuard:
    @staticmethod
    def can_approve(principal: Principal) -> bool:
        return principal.role == "approver"

    @staticmethod
    def assert_can_approve(principal: Principal) -> None:
        if principal.role != "approver":
            raise PermissionDeniedError("Vai trò không có quyền duyệt đề nghị.")

    @staticmethod
    def can_manage_cases(principal: Principal) -> bool:
        """Kiểm tra quyền tiếp nhận hoặc xử lý hồ sơ ca hỗ trợ."""
        return principal.role in ("support_agent", "agent", "operator", "approver")

    @staticmethod
    def assert_can_read_resources(principal: Principal) -> None:
        if principal.role != "customer" and not AccessGuard.can_manage_cases(principal):
            raise PermissionDeniedError("Vai trò không có quyền đọc dữ liệu.")

    async def get_accessible_order(
        self, session: AsyncSession, principal: Principal, order_id: str
    ) -> Order:
        """Lấy đơn hàng và chặn đọc chéo giữa các khách hàng."""
        self.assert_can_read_resources(principal)
        stmt = select(Order).where(Order.order_id == order_id)
        result = await session.execute(stmt)
        order = result.scalar_one_or_none()
        # Không tìm thấy hoặc không thuộc quyền đều trả cùng một thông báo lỗi
        if order is None:
            raise ResourceNotFoundError(f"Không tìm thấy đơn hàng '{order_id}'.")
        if (
            principal.role == "customer"
            and order.customer_id != principal.customer_id_mapping
        ):
            raise ResourceNotFoundError(f"Không tìm thấy đơn hàng '{order_id}'.")
        return order

    async def get_accessible_conversation(
        self, session: AsyncSession, principal: Principal, conversation_id: str
    ) -> Conversation:
        """Lấy phiên hội thoại và ngăn chặn khách hàng đọc chéo."""
        self.assert_can_read_resources(principal)
        stmt = select(Conversation).where(
            Conversation.conversation_id == conversation_id
        )
        result = await session.execute(stmt)
        conversation = result.scalar_one_or_none()
        if conversation is None:
            raise ResourceNotFoundError(
                f"Không tìm thấy hội thoại '{conversation_id}'."
            )
        if (
            principal.role == "customer"
            and conversation.principal_id != principal.principal_id
        ):
            raise ResourceNotFoundError(
                f"Không tìm thấy hội thoại '{conversation_id}'."
            )
        return conversation

    async def get_accessible_support_case(
        self, session: AsyncSession, principal: Principal, case_id: str
    ) -> SupportCase:
        """Lấy hồ sơ ca hỗ trợ và ngăn chặn đọc chéo."""
        self.assert_can_read_resources(principal)
        stmt = select(SupportCase).where(SupportCase.case_id == case_id)
        result = await session.execute(stmt)
        case = result.scalar_one_or_none()
        if case is None:
            raise ResourceNotFoundError(f"Không tìm thấy ca hỗ trợ '{case_id}'.")
        if principal.role == "customer" and case.principal_id != principal.principal_id:
            raise ResourceNotFoundError(f"Không tìm thấy ca hỗ trợ '{case_id}'.")
        return case

    async def get_accessible_action_request(
        self, session: AsyncSession, principal: Principal, request_id: str
    ) -> ActionRequest:
        """Lấy đề nghị hành động và ngăn chặn đọc chéo."""
        self.assert_can_read_resources(principal)
        stmt = select(ActionRequest).where(ActionRequest.request_id == request_id)
        result = await session.execute(stmt)
        request = result.scalar_one_or_none()
        if request is None:
            raise ResourceNotFoundError(f"Không tìm thấy đề nghị '{request_id}'.")
        if (
            principal.role == "customer"
            and request.principal_id != principal.principal_id
        ):
            raise ResourceNotFoundError(f"Không tìm thấy đề nghị '{request_id}'.")
        return request
