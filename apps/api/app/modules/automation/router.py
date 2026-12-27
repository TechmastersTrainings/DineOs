import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, assert_restaurant_access, get_current_user
from app.models.automation import AutomationExecution, AutomationRule
from app.modules.automation.schemas import (
    AutomationEvaluateRequest,
    AutomationExecutionResponse,
    AutomationRuleCreateRequest,
    AutomationRuleResponse,
)
from app.modules.automation.service import (
    _ensure_owner_or_admin,
    create_rule,
    evaluate_trigger,
    toggle_rule,
)

automation_router = APIRouter(
    prefix="/restaurants/{restaurant_id}/automations",
    tags=["Automation Engine"],
)


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@automation_router.post("/rules", response_model=AutomationRuleResponse, status_code=201)
def create_rule_endpoint(
    restaurant_id: uuid.UUID,
    payload: AutomationRuleCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AutomationRuleResponse:
    return AutomationRuleResponse.model_validate(
        create_rule(
            db,
            restaurant_id=restaurant_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@automation_router.get("/rules", response_model=list[AutomationRuleResponse])
def list_rules_endpoint(
    restaurant_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AutomationRuleResponse]:
    _ensure_owner_or_admin(current)
    assert_restaurant_access(current, restaurant_id)
    rows = db.scalars(
        select(AutomationRule)
        .where(AutomationRule.restaurant_id == restaurant_id)
        .order_by(AutomationRule.created_at.desc())
    ).all()
    return [AutomationRuleResponse.model_validate(r) for r in rows]


@automation_router.patch("/rules/{rule_id}/toggle", response_model=AutomationRuleResponse)
def toggle_rule_endpoint(
    restaurant_id: uuid.UUID,
    rule_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AutomationRuleResponse:
    return AutomationRuleResponse.model_validate(
        toggle_rule(db, restaurant_id=restaurant_id, rule_id=rule_id, actor=current)
    )


@automation_router.post("/evaluate", response_model=list[AutomationExecutionResponse])
def evaluate_endpoint(
    restaurant_id: uuid.UUID,
    payload: AutomationEvaluateRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AutomationExecutionResponse]:
    return [
        AutomationExecutionResponse.model_validate(e)
        for e in evaluate_trigger(db, restaurant_id=restaurant_id, payload=payload, actor=current)
    ]


@automation_router.get("/executions", response_model=list[AutomationExecutionResponse])
def list_executions_endpoint(
    restaurant_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AutomationExecutionResponse]:
    _ensure_owner_or_admin(current)
    assert_restaurant_access(current, restaurant_id)
    rows = db.scalars(
        select(AutomationExecution)
        .where(AutomationExecution.restaurant_id == restaurant_id)
        .order_by(AutomationExecution.executed_at.desc())
        .limit(100)
    ).all()
    return [AutomationExecutionResponse.model_validate(r) for r in rows]
