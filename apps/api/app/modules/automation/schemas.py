import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AutomationRuleCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    trigger_event: str = Field(min_length=2, max_length=64)
    condition: dict[str, Any] | None = None
    action_type: str = Field(min_length=2, max_length=64)
    action_config: dict[str, Any] | None = None
    max_retries: int = Field(default=3, ge=0, le=10)
    requires_approval: bool = False


class AutomationRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    trigger_event: str
    action_type: str
    max_retries: int
    requires_approval: bool
    is_active: bool
    created_at: datetime


class AutomationEvaluateRequest(BaseModel):
    trigger_event: str = Field(min_length=2, max_length=64)
    idempotency_key: str = Field(min_length=4, max_length=96)
    payload: dict[str, Any] = Field(default_factory=dict)


class AutomationExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rule_id: uuid.UUID
    trigger_event: str
    idempotency_key: str
    status: str
    attempt_count: int
    result_json: str | None
    error_message: str | None
    executed_at: datetime
