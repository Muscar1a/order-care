from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class QuoteCreateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_type: Literal["cancel", "refund"]
    reason: str = Field(min_length=1, max_length=500)


class QuoteOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    quote_id: str
    order_id: str
    action_type: str
    amount_centavos: int
    reason: str
    policy_clause_id: str
    policy_version: str
    confirmation_token: str
    expires_at_utc: datetime
    status: str
    created_at_utc: datetime


class QuoteConfirmInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation_token: str = Field(min_length=16, max_length=64)
