import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

DataClassification = Literal["ACTUAL", "PREDICTION", "RECOMMENDATION", "MIXED"]


class AssistantQueryRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    branch_id: uuid.UUID | None = None


class AssistantMetric(BaseModel):
    label: str
    value: str
    data_type: Literal["ACTUAL", "PREDICTION", "RECOMMENDATION"]
    detail: str | None = None


class AssistantQueryResponse(BaseModel):
    question: str
    intent: str
    answer: str
    data_type: DataClassification
    metrics: list[AssistantMetric]
    sources: list[str]
    disclaimer: str | None = None
    read_only: bool = True
    suggested_questions: list[str]
    generated_at: datetime


class AssistantPromptsResponse(BaseModel):
    prompts: list[str]
    role: str
    read_only: bool = True
