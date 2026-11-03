"""Policy schemas for RAG retrieval and citation — PRD §6.2, FR-06."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PolicyClauseOutput(BaseModel):
    """Chi tiết một điều khoản chính sách được truy xuất."""

    model_config = ConfigDict(from_attributes=True)

    clause_id: str
    rule_id: str
    topic: str
    language: Literal["vi", "en"]
    title: str
    text_content: str
    policy_version: str
    effective_from: datetime
    effective_to: datetime
    score: float = Field(
        default=0.0, description="Độ tương đồng ngữ nghĩa (0.0 đến 1.0)"
    )


class PolicySearchQuery(BaseModel):
    """Yêu cầu tìm kiếm điều khoản chính sách."""

    query: str = Field(min_length=1, max_length=1000)
    language: Literal["vi", "en"] = "vi"
    version: str = "AMAZON-1.0"
    topic: str | None = None
    business_time: datetime | None = None
    limit: int = Field(default=5, ge=1, le=5)


class CitationVerificationResult(BaseModel):
    """Kết quả kiểm tra nguồn trích điều khoản chính sách — PRD M2-05."""

    model_config = ConfigDict(from_attributes=True)

    is_valid: bool
    needs_review: bool
    clause_id: str
    policy_version: str
    clause: PolicyClauseOutput | None = None
    reason: str | None = None

