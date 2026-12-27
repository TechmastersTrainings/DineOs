import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, get_current_user
from app.modules.assistant.schemas import (
    AssistantPromptsResponse,
    AssistantQueryRequest,
    AssistantQueryResponse,
)
from app.modules.assistant.service import ask_business_assistant, get_suggested_prompts

assistant_router = APIRouter(
    prefix="/restaurants/{restaurant_id}/assistant",
    tags=["ai-assistant"],
)


@assistant_router.get("/prompts", response_model=AssistantPromptsResponse)
def prompts(
    restaurant_id: uuid.UUID,
    actor: AuthenticatedUser = Depends(get_current_user),
) -> AssistantPromptsResponse:
    return get_suggested_prompts(restaurant_id=restaurant_id, actor=actor)


@assistant_router.post("/ask", response_model=AssistantQueryResponse)
def ask(
    restaurant_id: uuid.UUID,
    payload: AssistantQueryRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> AssistantQueryResponse:
    ip = request.client.host if request.client else None
    return ask_business_assistant(
        db,
        restaurant_id=restaurant_id,
        payload=payload,
        actor=actor,
        ip_address=ip,
    )
