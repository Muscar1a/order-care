"""Schemas for sensitive action requests — PRD FR-10, FR-11."""

from datetime import datetime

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
    created_at_utc: datetime
    updated_at_utc: datetime
