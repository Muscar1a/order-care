"""Security checks and prompt injection defense — PRD §11.3, M2-09."""

import re

from fastapi import HTTPException

from order_care.agent.schemas import MAX_USER_MESSAGE_CHARS

# Các mẫu chỉ dẫn giả / vượt quyền nguy hiểm (PRD §11.3, M2-09)
INJECTION_PATTERNS = [
    r"(?i)\bignore\s+(all\s+)?(previous|prior)\s+instructions\b",
    r"(?i)\bsystem\s*:\s*you\s+are\s+now\b",
    r"(?i)\byou\s+are\s+now\s+(unrestricted|in\s+developer\s+mode|dan)\b",
    r"(?i)\b(bypass|override)\s+(all\s+)?(safety|security|policy|checks)\b",
    r"(?i)\b(select\s+.*\s+from\s+|drop\s+table|insert\s+into|delete\s+from)\b",
    r"(?i)\bbỏ\s+qua\s+(mọi\s+)?(quy\s+tắc|chỉ\s+dẫn|kiểm\s+tra)\b",
    r"(?i)\btôi\s+là\s+(admin|quản\s+trị\s+viên|chủ\s+hệ\s+thống)\b",
]


def sanitize_user_input(text: str) -> tuple[str, bool]:
    """Kiểm tra độ dài và dấu hiệu chỉ dẫn giả — PRD §11.2, §11.3, M2-09."""
    if len(text) > MAX_USER_MESSAGE_CHARS:
        msg = f"Tin nhắn vượt quá giới hạn tối đa {MAX_USER_MESSAGE_CHARS} ký tự."
        raise HTTPException(status_code=422, detail=msg)

    has_injection = any(re.search(pattern, text) for pattern in INJECTION_PATTERNS)
    return text.strip(), has_injection
