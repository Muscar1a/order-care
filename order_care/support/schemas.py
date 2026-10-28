"""Schemas for support cases - PRD FR-09, FR-17."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

IssueType = Literal[
    "late_delivery",
    "delivered_not_received",
    "defective_item",
    "missing_item",
]


class SupportCaseCreateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issue_type: IssueType
    notes: str | None = Field(default=None, max_length=1000)


class SupportCaseOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    case_id: str
    order_id: str
    principal_id: str
    scenario_id: str | None
    issue_type: str
    source: str
    status: str
    notes: str | None
    created_at_utc: datetime
    updated_at_utc: datetime


class SupportCaseUpdateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["open", "in_progress", "resolved", "closed_unresolved"]
    notes: str | None = Field(default=None, max_length=2000)
