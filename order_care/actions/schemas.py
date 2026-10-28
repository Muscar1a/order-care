"""Schemas for sensitive action requests — PRD FR-10, FR-11."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CancelRequestInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation_token: str = Field(min_length=16, max_length=64)


class ActionRequestOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    request_id: str
    order_id: str
    principal_id: str
    dataset_release_id: str
    scenario_id: str | None
    action_type: str
    amount_centavos: int
    reason: str
    policy_clause_id: str
    policy_version: str
    quote_id: str
    status: str
    version: int
    is_active: bool
    approval_expires_at_utc: datetime
    execution_status: str | None = None
    created_at_utc: datetime
    updated_at_utc: datetime


class RefundRequestInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation_token: str = Field(min_length=16, max_length=64)


class ApprovalDecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approved", "rejected"]
    reason: str = Field(min_length=1, max_length=1000)
    request_version: int = Field(ge=1)


class ApprovalDecisionOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    decision_id: str
    request_id: str
    request_version: int
    approver_id: str
    decision: str
    reason: str
    decided_at_utc: datetime


class ExecuteActionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idempotency_key: str = Field(min_length=1, max_length=128)


class ExecutionOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    execution_id: str
    request_id: str
    idempotency_key: str
    result_status: str
    amount_centavos: int
    executed_at_utc: datetime
