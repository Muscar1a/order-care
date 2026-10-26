"""Dịch vụ xác thực và quản lý phiên — M1-02, FR-01, NFR-05."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from order_care.db.models import Principal, UserSession

password_hasher = PasswordHash.recommended()


def hash_token(raw_token: str) -> str:
    """Băm mã phiên bằng SHA-256 trước khi lưu vào cơ sở dữ liệu."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AuthService:
    """Xử lý xác thực tài khoản và vòng đời phiên đăng nhập."""

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """Kiểm tra mật khẩu qua Argon2."""
        return password_hasher.verify(plain_password, hashed_password)

    @staticmethod
    def hash_password(plain_password: str) -> str:
        """Băm mật khẩu người dùng bằng Argon2."""
        return password_hasher.hash(plain_password)

    async def authenticate(
        self, session: AsyncSession, username: str, plain_password: str
    ) -> Principal | None:
        """Xác minh thông tin đăng nhập của người dùng."""
        stmt = select(Principal).where(Principal.username == username)
        result = await session.execute(stmt)
        principal = result.scalar_one_or_none()

        if principal is None:
            return None
        if not self.verify_password(plain_password, principal.password_hash):
            return None
        return principal

    async def create_session(
        self,
        session: AsyncSession,
        principal_id: str,
        duration_hours: int = 24,
    ) -> tuple[UserSession, str]:
        """Tạo phiên làm việc mới và trả về đối tượng phiên kèm mã gốc."""
        raw_token = secrets.token_urlsafe(32)
        csrf_token = secrets.token_hex(32)
        token_hash = hash_token(raw_token)
        now = utc_now()

        user_session = UserSession(
            session_id=f"sess_{secrets.token_hex(16)}",
            session_token_hash=token_hash,
            principal_id=principal_id,
            csrf_token=csrf_token,
            is_revoked=False,
            expires_at_utc=now + timedelta(hours=duration_hours),
            created_at_utc=now,
            last_active_at_utc=now,
        )
        session.add(user_session)
        await session.flush()
        return user_session, raw_token

    async def get_session_by_token(
        self, session: AsyncSession, raw_token: str
    ) -> tuple[UserSession, Principal] | None:
        """Đọc và xác thực phiên từ mã nguyên bản."""
        token_hash = hash_token(raw_token)
        now = utc_now()

        stmt = (
            select(UserSession)
            .options(selectinload(UserSession.principal))
            .where(
                UserSession.session_token_hash == token_hash,
                UserSession.is_revoked.is_(False),
                UserSession.expires_at_utc > now,
            )
        )
        result = await session.execute(stmt)
        user_session = result.scalar_one_or_none()

        if user_session is None:
            return None

        # Cập nhật thời điểm hoạt động gần nhất
        user_session.last_active_at_utc = now
        await session.flush()
        return user_session, user_session.principal

    async def revoke_session(self, session: AsyncSession, raw_token: str) -> bool:
        """Thu hồi phiên làm việc khi đăng xuất."""
        token_hash = hash_token(raw_token)
        stmt = select(UserSession).where(UserSession.session_token_hash == token_hash)
        result = await session.execute(stmt)
        user_session = result.scalar_one_or_none()

        if user_session is None:
            return False

        user_session.is_revoked = True
        await session.flush()
        return True
