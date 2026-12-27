import json
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_restaurant_access
from app.models.automation import AutomationExecution, AutomationRule
from app.models.enums import UserRole
from app.modules.automation.schemas import (
    AutomationEvaluateRequest,
    AutomationRuleCreateRequest,
)

# Sensitive financial actions ALWAYS require explicit human approval.
SENSITIVE_FINANCIAL_ACTIONS = frozenset(
    {"ISSUE_REFUND", "APPROVE_DISCOUNT", "EXECUTE_PAYMENT", "ADJUST_SALARY"}
)


def _ensure_owner_or_admin(actor: AuthenticatedUser) -> None:
    if actor.role not in {UserRole.OWNER, UserRole.SUPER_ADMIN}:
        raise AppError(
            message="Automation rules are restricted to Restaurant Owners.",
            status_code=403,
            code="FORBIDDEN",
        )


def create_rule(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    payload: AutomationRuleCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> AutomationRule:
    _ensure_owner_or_admin(actor)
    assert_restaurant_access(actor, restaurant_id)
    action_upper = payload.action_type.strip().upper()
    force_approval = payload.requires_approval or (action_upper in SENSITIVE_FINANCIAL_ACTIONS)

    rule = AutomationRule(
        restaurant_id=restaurant_id,
        name=payload.name.strip(),
        trigger_event=payload.trigger_event.strip().lower(),
        condition_json=json.dumps(payload.condition) if payload.condition else None,
        action_type=action_upper,
        action_config_json=json.dumps(payload.action_config) if payload.action_config else None,
        max_retries=payload.max_retries,
        requires_approval=force_approval,
        is_active=True,
    )
    db.add(rule)
    db.flush()
    record_audit_log(
        db,
        action="automation.rule_created",
        resource_type="automation_rule",
        resource_id=rule.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"trigger": rule.trigger_event, "action": rule.action_type},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(rule)
    return rule


def toggle_rule(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    rule_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> AutomationRule:
    _ensure_owner_or_admin(actor)
    assert_restaurant_access(actor, restaurant_id)
    rule = db.scalar(
        select(AutomationRule).where(
            AutomationRule.id == rule_id,
            AutomationRule.restaurant_id == restaurant_id,
        )
    )
    if rule is None:
        raise AppError(message="Automation rule not found.", status_code=404)
    rule.is_active = not rule.is_active
    db.commit()
    db.refresh(rule)
    return rule


def evaluate_trigger(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    payload: AutomationEvaluateRequest,
    actor: AuthenticatedUser,
) -> list[AutomationExecution]:
    _ensure_owner_or_admin(actor)
    assert_restaurant_access(actor, restaurant_id)
    event = payload.trigger_event.strip().lower()

    rules = list(
        db.scalars(
            select(AutomationRule).where(
                AutomationRule.restaurant_id == restaurant_id,
                AutomationRule.trigger_event == event,
                AutomationRule.is_active.is_(True),
            )
        ).all()
    )

    executions: list[AutomationExecution] = []
    for rule in rules:
        existing = db.scalar(
            select(AutomationExecution).where(
                AutomationExecution.rule_id == rule.id,
                AutomationExecution.idempotency_key == payload.idempotency_key,
            )
        )
        if existing is not None:
            executions.append(existing)
            continue

        status = "AWAITING_APPROVAL" if rule.requires_approval else "SUCCEEDED"
        result = {
            "action_type": rule.action_type,
            "requires_approval": rule.requires_approval,
            "trigger_payload_keys": sorted(payload.payload.keys()),
        }
        exec_row = AutomationExecution(
            restaurant_id=restaurant_id,
            rule_id=rule.id,
            trigger_event=event,
            idempotency_key=payload.idempotency_key,
            status=status,
            attempt_count=1,
            result_json=json.dumps(result),
        )
        db.add(exec_row)
        db.flush()
        executions.append(exec_row)

    db.commit()
    for row in executions:
        db.refresh(row)
    return executions
