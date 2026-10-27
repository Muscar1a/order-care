from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ActionType = Literal["cancel", "refund"]

DisputeType = Literal[
    "missing_item",
    "defective_item",
    "delivered_not_received",
]

EligibilityStatus = Literal[
    "eligible",
    "ineligible",
    "needs_review",
]


class EligibilityInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_type: ActionType
    dispute_type: DisputeType | None = None


class EligibilityOutput(BaseModel):
    order_id: str
    action_type: ActionType
    status: EligibilityStatus

    amount_centavos: int = Field(ge=0)
    currency: Literal["BRL"] = "BRL"

    requires_approval: bool
    requires_human_review: bool

    reason_codes: list[str]
    rule_id: str
    message: str

    policy_clause_ids: list[str]
    policy_version: str

    dataset_release_id: str | None
    scenario_id: str | None
    business_time: datetime | None

    existing_request_id: str | None = None
    data_issues: list[str] = Field(default_factory=list)
