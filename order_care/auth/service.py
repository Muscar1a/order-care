"""Dịch vụ xác thực và quản lý phiên — M1-02, FR-01, NFR-05."""

import hashlib
import re
import secrets
import time
import uuid
from datetime import UTC, datetime, timedelta

from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from order_care.db.models import Principal, UserSession

password_hasher = PasswordHash.recommended()

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
HEX_SHA256_REGEX = re.compile(r"^[a-fA-F0-9]{64}$")

# Chống tấn công Brute-Force (tối đa 5 lần thử sai trong 300 giây)
_login_failures: dict[str, list[float]] = {}
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_WINDOW_SECONDS = 300.0


class AuthError(Exception):
    pass


class InvalidEmailError(AuthError):
    pass


class WeakPasswordError(AuthError):
    pass


class UserAlreadyExistsError(AuthError):
    pass


class AccountLockedError(AuthError):
    def __init__(self, retry_after: int):
        super().__init__(
            f"Tài khoản tạm thời bị khóa do nhiều lần đăng nhập sai. Vui lòng thử lại sau {retry_after} giây."
        )
        self.retry_after = retry_after


def hash_token(raw_token: str) -> str:
    """Băm mã phiên bằng SHA-256 trước khi lưu vào cơ sở dữ liệu."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def utc_now() -> datetime:
    return datetime.now(UTC)


class AuthService:
    """Xử lý xác thực tài khoản và vòng đời phiên đăng nhập."""

    @staticmethod
    def is_locked(identifier: str) -> tuple[bool, int]:
        """Kiểm tra tài khoản/IP có đang trong thời gian bị khóa do brute force hay không."""
        now = time.time()
        attempts = [
            t
            for t in _login_failures.get(identifier, [])
            if now - t < LOCKOUT_WINDOW_SECONDS
        ]
        _login_failures[identifier] = attempts
        if len(attempts) >= MAX_FAILED_ATTEMPTS:
            oldest = attempts[0]
            remaining = int(LOCKOUT_WINDOW_SECONDS - (now - oldest))
            return True, max(remaining, 1)
        return False, 0

    @staticmethod
    def record_failure(identifier: str) -> tuple[bool, int]:
        """Ghi nhận một lần đăng nhập thất bại và kiểm tra ngưỡng khóa."""
        now = time.time()
        attempts = [
            t
            for t in _login_failures.get(identifier, [])
            if now - t < LOCKOUT_WINDOW_SECONDS
        ]
        attempts.append(now)
        _login_failures[identifier] = attempts
        if len(attempts) >= MAX_FAILED_ATTEMPTS:
            oldest = attempts[0]
            remaining = int(LOCKOUT_WINDOW_SECONDS - (now - oldest))
            return True, max(remaining, 1)
        return False, 0

    @staticmethod
    def clear_failures(identifier: str) -> None:
        """Xóa bộ đếm số lần thất bại khi đăng nhập thành công."""
        _login_failures.pop(identifier, None)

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
        stmt = select(Principal).where(Principal.username == username.strip().lower())
        result = await session.execute(stmt)
        principal = result.scalar_one_or_none()

        if principal is None:
            return None
        if self.verify_password(plain_password, principal.password_hash):
            return principal
        try_digest = hashlib.sha256(
            f"order_care_auth_v1:{plain_password}".encode()
        ).hexdigest()
        if self.verify_password(try_digest, principal.password_hash):
            return principal
        return None

    async def register_user(
        self,
        session: AsyncSession,
        email: str,
        password_digest: str,
        full_name: str,
        role: str = "customer",
    ) -> tuple[Principal, UserSession, str]:
        """Đăng ký tài khoản mới chuẩn production với băm Argon2id và phiên bảo mật."""
        clean_email = email.strip().lower()
        if not EMAIL_REGEX.match(clean_email):
            raise InvalidEmailError(
                "Địa chỉ email không đúng định dạng chuẩn RFC 5322."
            )

        if not HEX_SHA256_REGEX.match(password_digest):
            raise WeakPasswordError(
                "Mật khẩu mã hóa không hợp lệ hoặc không đúng chuẩn."
            )

        clean_name = full_name.strip()
        if len(clean_name) < 2 or len(clean_name) > 128:
            raise WeakPasswordError("Họ và tên phải có độ dài từ 2 đến 128 ký tự.")

        # Kiểm tra trùng lặp email
        stmt = select(Principal).where(Principal.username == clean_email)
        existing = (await session.execute(stmt)).scalar_one_or_none()
        if existing:
            raise UserAlreadyExistsError("Địa chỉ email này đã được đăng ký.")

        principal_id = f"princ_{uuid.uuid4().hex[:16]}"
        customer_id = f"cust_{uuid.uuid4().hex[:16]}" if role == "customer" else None
        argon2_hash = self.hash_password(password_digest)

        principal = Principal(
            principal_id=principal_id,
            username=clean_email,
            password_hash=argon2_hash,
            role=role,
            full_name=clean_name,
            customer_id_mapping=customer_id,
            created_at_utc=utc_now(),
        )
        session.add(principal)
        await session.flush()

        user_session, raw_token = await self.create_session(
            session, principal.principal_id
        )
        return principal, user_session, raw_token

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
