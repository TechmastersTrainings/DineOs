import secrets
import uuid
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser
from app.models.auth import AuditLog, User
from app.models.enums import UserRole
from app.models.saas import (
    PlatformSetting,
    RestaurantSubscription,
    SubscriptionPayment,
    SubscriptionPlan,
    SupportAccessSession,
    SupportTicket,
)
from app.models.tables import DiningTable
from app.models.tenant import Branch, Restaurant
from app.modules.saas.schemas import (
    PlanCreateRequest,
    PlanUpdateRequest,
    PlatformMetricsResponse,
    PlatformSettingUpsertRequest,
    RestaurantStatusRequest,
    RestaurantUsageResponse,
    SubscriptionAssignRequest,
    SubscriptionPaymentCreateRequest,
    SupportAccessCreateRequest,
    SupportTicketCreateRequest,
    SupportTicketUpdateRequest,
)


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _ensure_super_admin(actor: AuthenticatedUser) -> None:
    if actor.role != UserRole.SUPER_ADMIN:
        raise AppError(
            message="Platform SaaS administration is restricted to Techmasters Super Admins.",
            status_code=403,
            code="FORBIDDEN",
        )


def create_plan(
    db: Session,
    *,
    payload: PlanCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> SubscriptionPlan:
    _ensure_super_admin(actor)
    code = payload.code.strip().upper()
    if db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.code == code)) is not None:
        raise AppError(message=f"Plan code '{code}' already exists.", status_code=409)

    plan = SubscriptionPlan(
        code=code,
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        monthly_price=_money(Decimal(payload.monthly_price)),
        annual_price=_money(Decimal(payload.annual_price)),
        currency_code=payload.currency_code.upper(),
        max_branches=payload.max_branches,
        max_users=payload.max_users,
        trial_days=payload.trial_days,
        feature_flags=payload.feature_flags,
        is_active=True,
    )
    db.add(plan)
    db.flush()
    record_audit_log(
        db,
        action="saas.plan_created",
        resource_type="subscription_plan",
        resource_id=plan.id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"code": plan.code, "monthly_price": str(plan.monthly_price)},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(plan)
    return plan


def list_plans(db: Session, *, actor: AuthenticatedUser) -> list[SubscriptionPlan]:
    _ensure_super_admin(actor)
    return list(
        db.scalars(select(SubscriptionPlan).order_by(SubscriptionPlan.monthly_price.asc())).all()
    )


def update_plan(
    db: Session,
    *,
    plan_id: uuid.UUID,
    payload: PlanUpdateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> SubscriptionPlan:
    _ensure_super_admin(actor)
    plan = db.get(SubscriptionPlan, plan_id)
    if plan is None:
        raise AppError(message="Subscription plan not found.", status_code=404)

    for field, value in payload.model_dump(exclude_unset=True).items():
        if field in {"monthly_price", "annual_price"} and value is not None:
            setattr(plan, field, _money(Decimal(value)))
        else:
            setattr(plan, field, value)

    record_audit_log(
        db,
        action="saas.plan_updated",
        resource_type="subscription_plan",
        resource_id=plan.id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(plan)
    return plan


def assign_subscription(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    payload: SubscriptionAssignRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> RestaurantSubscription:
    _ensure_super_admin(actor)
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise AppError(message="Restaurant not found.", status_code=404)
    plan = db.get(SubscriptionPlan, payload.plan_id)
    if plan is None:
        raise AppError(message="Subscription plan not found.", status_code=404)

    now = datetime.now(UTC)
    period_days = 365 if payload.billing_cycle == "ANNUAL" else 30
    trial_ends = now + timedelta(days=plan.trial_days) if payload.status == "TRIAL" else None

    sub = db.scalar(
        select(RestaurantSubscription).where(RestaurantSubscription.restaurant_id == restaurant_id)
    )
    if sub is None:
        sub = RestaurantSubscription(
            restaurant_id=restaurant_id,
            plan_id=plan.id,
            status=payload.status,
            billing_cycle=payload.billing_cycle,
            trial_ends_at=trial_ends,
            current_period_start=now,
            current_period_end=trial_ends or (now + timedelta(days=period_days)),
            auto_renew=payload.auto_renew,
            custom_max_branches=payload.custom_max_branches,
            custom_max_users=payload.custom_max_users,
        )
        db.add(sub)
        db.flush()
    else:
        sub.plan_id = plan.id
        sub.status = payload.status
        sub.billing_cycle = payload.billing_cycle
        sub.trial_ends_at = trial_ends
        sub.current_period_start = now
        sub.current_period_end = trial_ends or (now + timedelta(days=period_days))
        sub.auto_renew = payload.auto_renew
        sub.custom_max_branches = payload.custom_max_branches
        sub.custom_max_users = payload.custom_max_users

    record_audit_log(
        db,
        action="saas.subscription_assigned",
        resource_type="restaurant_subscription",
        resource_id=sub.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"plan_code": plan.code, "status": sub.status, "cycle": sub.billing_cycle},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(sub)
    return sub


def get_subscription(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> RestaurantSubscription:
    _ensure_super_admin(actor)
    sub = db.scalar(
        select(RestaurantSubscription).where(RestaurantSubscription.restaurant_id == restaurant_id)
    )
    if sub is None:
        raise AppError(message="Subscription not found for this restaurant.", status_code=404)
    return sub


def renew_subscription(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    days: int,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> RestaurantSubscription:
    _ensure_super_admin(actor)
    sub = get_subscription(db, restaurant_id=restaurant_id, actor=actor)
    now = datetime.now(UTC)
    current_end = (
        sub.current_period_end.replace(tzinfo=UTC)
        if sub.current_period_end.tzinfo is None
        else sub.current_period_end
    )
    base = current_end if current_end > now else now
    sub.current_period_end = base + timedelta(days=days)
    sub.status = "ACTIVE"
    record_audit_log(
        db,
        action="saas.subscription_renewed",
        resource_type="restaurant_subscription",
        resource_id=sub.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"days": days, "new_period_end": sub.current_period_end.isoformat()},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(sub)
    return sub


def record_subscription_payment(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    payload: SubscriptionPaymentCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> SubscriptionPayment:
    _ensure_super_admin(actor)
    sub = get_subscription(db, restaurant_id=restaurant_id, actor=actor)
    ref = payload.transaction_ref.strip()
    if (
        db.scalar(select(SubscriptionPayment).where(SubscriptionPayment.transaction_ref == ref))
        is not None
    ):
        raise AppError(
            message=f"Duplicate payment reference '{ref}'. Payment already recorded.",
            status_code=409,
        )

    payment = SubscriptionPayment(
        subscription_id=sub.id,
        restaurant_id=restaurant_id,
        amount=_money(Decimal(payload.amount)),
        currency_code=payload.currency_code.upper(),
        payment_method=payload.payment_method,
        transaction_ref=ref,
        status="CONFIRMED",
        billing_period_label=payload.billing_period_label,
        recorded_by_user_id=actor.user.id,
    )
    db.add(payment)
    if sub.status in {"TRIAL", "PAST_DUE", "EXPIRED"}:
        sub.status = "ACTIVE"
    db.flush()

    record_audit_log(
        db,
        action="saas.payment_recorded",
        resource_type="subscription_payment",
        resource_id=payment.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"amount": str(payment.amount), "transaction_ref": ref},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(payment)
    return payment


def list_subscription_payments(
    db: Session,
    *,
    actor: AuthenticatedUser,
    restaurant_id: uuid.UUID | None = None,
) -> list[SubscriptionPayment]:
    _ensure_super_admin(actor)
    q = select(SubscriptionPayment)
    if restaurant_id is not None:
        q = q.where(SubscriptionPayment.restaurant_id == restaurant_id)
    return list(db.scalars(q.order_by(SubscriptionPayment.paid_at.desc())).all())


def set_restaurant_status(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    payload: RestaurantStatusRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> dict[str, object]:
    _ensure_super_admin(actor)
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise AppError(message="Restaurant not found.", status_code=404)

    restaurant.is_active = payload.is_active
    record_audit_log(
        db,
        action="saas.restaurant_activated" if payload.is_active else "saas.restaurant_suspended",
        resource_type="restaurant",
        resource_id=restaurant.id,
        restaurant_id=restaurant.id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"reason": payload.reason.strip()},
        ip_address=ip_address,
    )
    db.commit()
    return {
        "restaurant_id": str(restaurant.id),
        "is_active": restaurant.is_active,
        "reason": payload.reason.strip(),
    }


def get_restaurant_usage(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> RestaurantUsageResponse:
    _ensure_super_admin(actor)
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise AppError(message="Restaurant not found.", status_code=404)

    branches_used = int(
        db.scalar(
            select(func.count(Branch.id)).where(
                Branch.restaurant_id == restaurant_id,
                Branch.is_active.is_(True),
            )
        )
        or 0
    )
    users_used = int(
        db.scalar(
            select(func.count(User.id)).where(
                User.restaurant_id == restaurant_id,
                User.is_active.is_(True),
            )
        )
        or 0
    )
    tables_count = int(
        db.scalar(
            select(func.count(DiningTable.id)).where(
                DiningTable.restaurant_id == restaurant_id,
                DiningTable.is_active.is_(True),
            )
        )
        or 0
    )

    sub = db.scalar(
        select(RestaurantSubscription).where(RestaurantSubscription.restaurant_id == restaurant_id)
    )
    plan = db.get(SubscriptionPlan, sub.plan_id) if sub is not None else None

    return RestaurantUsageResponse(
        restaurant_id=restaurant_id,
        plan_code=plan.code if plan else None,
        subscription_status=sub.status if sub else None,
        branches_used=branches_used,
        max_branches=(sub.custom_max_branches if sub and sub.custom_max_branches else None)
        or (plan.max_branches if plan else None),
        users_used=users_used,
        max_users=(sub.custom_max_users if sub and sub.custom_max_users else None)
        or (plan.max_users if plan else None),
        tables_count=tables_count,
        feature_flags=plan.feature_flags if plan else {},
    )


def get_platform_metrics(
    db: Session,
    *,
    actor: AuthenticatedUser,
) -> PlatformMetricsResponse:
    """Compute real-time SaaS KPIs (MRR, ARR, platform revenue) directly from database rows."""
    _ensure_super_admin(actor)

    restaurants = list(db.scalars(select(Restaurant)).all())
    total_rest = len(restaurants)
    active_rest = sum(1 for r in restaurants if r.is_active)
    suspended_rest = total_rest - active_rest

    subs = list(db.scalars(select(RestaurantSubscription)).all())
    plans = {p.id: p for p in db.scalars(select(SubscriptionPlan)).all()}

    trial_cnt = sum(1 for s in subs if s.status == "TRIAL")
    active_cnt = sum(1 for s in subs if s.status == "ACTIVE")
    expired_cnt = sum(1 for s in subs if s.status == "EXPIRED")

    mrr = Decimal("0.00")
    for s in subs:
        if s.status != "ACTIVE":
            continue
        plan = plans.get(s.plan_id)
        if plan is None:
            continue
        if s.billing_cycle == "ANNUAL":
            mrr += Decimal(plan.annual_price) / Decimal("12")
        else:
            mrr += Decimal(plan.monthly_price)
    mrr = _money(mrr)
    arr = _money(mrr * Decimal("12"))

    payments = list(
        db.scalars(
            select(SubscriptionPayment).where(SubscriptionPayment.status == "CONFIRMED")
        ).all()
    )
    platform_rev = _money(sum((Decimal(p.amount) for p in payments), Decimal("0.00")))

    open_tickets = int(
        db.scalar(
            select(func.count(SupportTicket.id)).where(
                SupportTicket.status.in_(["OPEN", "IN_PROGRESS"])
            )
        )
        or 0
    )

    return PlatformMetricsResponse(
        total_restaurants=total_rest,
        active_restaurants=active_rest,
        suspended_restaurants=suspended_rest,
        trial_subscriptions=trial_cnt,
        active_subscriptions=active_cnt,
        expired_subscriptions=expired_cnt,
        mrr=mrr,
        arr=arr,
        total_platform_revenue=platform_rev,
        open_support_tickets=open_tickets,
    )


def create_support_ticket(
    db: Session,
    *,
    payload: SupportTicketCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> SupportTicket:
    ticket_number = f"TKT-{secrets.token_hex(3).upper()}"
    ticket = SupportTicket(
        ticket_number=ticket_number,
        restaurant_id=actor.restaurant_id,
        created_by_user_id=actor.user.id,
        subject=payload.subject.strip(),
        description=payload.description.strip(),
        priority=payload.priority,
        status="OPEN",
    )
    db.add(ticket)
    db.flush()
    record_audit_log(
        db,
        action="support.ticket_created",
        resource_type="support_ticket",
        resource_id=ticket.id,
        restaurant_id=actor.restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"ticket_number": ticket_number},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(ticket)
    return ticket


def list_my_support_tickets(
    db: Session,
    *,
    actor: AuthenticatedUser,
) -> list[SupportTicket]:
    if actor.role == UserRole.SUPER_ADMIN:
        return list(
            db.scalars(select(SupportTicket).order_by(SupportTicket.created_at.desc())).all()
        )
    if actor.restaurant_id is None:
        return []
    return list(
        db.scalars(
            select(SupportTicket)
            .where(SupportTicket.restaurant_id == actor.restaurant_id)
            .order_by(SupportTicket.created_at.desc())
        ).all()
    )


def list_all_support_tickets(
    db: Session,
    *,
    actor: AuthenticatedUser,
) -> list[SupportTicket]:
    _ensure_super_admin(actor)
    return list(db.scalars(select(SupportTicket).order_by(SupportTicket.created_at.desc())).all())


def update_support_ticket(
    db: Session,
    *,
    ticket_id: uuid.UUID,
    payload: SupportTicketUpdateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> SupportTicket:
    _ensure_super_admin(actor)
    ticket = db.get(SupportTicket, ticket_id)
    if ticket is None:
        raise AppError(message="Support ticket not found.", status_code=404)

    if payload.status is not None:
        ticket.status = payload.status
        if payload.status in {"RESOLVED", "CLOSED"}:
            ticket.resolved_at = datetime.now(UTC)
    if payload.priority is not None:
        ticket.priority = payload.priority
    if payload.resolution_note is not None:
        ticket.resolution_note = payload.resolution_note.strip()
    ticket.assigned_to_user_id = actor.user.id

    record_audit_log(
        db,
        action="support.ticket_updated",
        resource_type="support_ticket",
        resource_id=ticket.id,
        restaurant_id=ticket.restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"status": ticket.status},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(ticket)
    return ticket


def create_support_access_session(
    db: Session,
    *,
    payload: SupportAccessCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> SupportAccessSession:
    """Create a time-limited, reason-gated, explicitly audited support access session."""
    _ensure_super_admin(actor)
    if db.get(Restaurant, payload.restaurant_id) is None:
        raise AppError(message="Restaurant not found.", status_code=404)

    now = datetime.now(UTC)
    session = SupportAccessSession(
        restaurant_id=payload.restaurant_id,
        admin_user_id=actor.user.id,
        ticket_id=payload.ticket_id,
        reason=payload.reason.strip(),
        status="ACTIVE",
        created_at=now,
        expires_at=now + timedelta(minutes=payload.duration_minutes),
    )
    db.add(session)
    db.flush()
    record_audit_log(
        db,
        action="saas.support_access_granted",
        resource_type="support_access_session",
        resource_id=session.id,
        restaurant_id=payload.restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={
            "reason": session.reason,
            "duration_minutes": payload.duration_minutes,
            "expires_at": session.expires_at.isoformat(),
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(session)
    return session


def list_support_access_sessions(
    db: Session,
    *,
    actor: AuthenticatedUser,
) -> list[SupportAccessSession]:
    _ensure_super_admin(actor)
    return list(
        db.scalars(
            select(SupportAccessSession).order_by(SupportAccessSession.created_at.desc())
        ).all()
    )


def revoke_support_access_session(
    db: Session,
    *,
    session_id: uuid.UUID,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> SupportAccessSession:
    _ensure_super_admin(actor)
    session = db.get(SupportAccessSession, session_id)
    if session is None:
        raise AppError(message="Support access session not found.", status_code=404)
    session.status = "REVOKED"
    session.revoked_at = datetime.now(UTC)
    record_audit_log(
        db,
        action="saas.support_access_revoked",
        resource_type="support_access_session",
        resource_id=session.id,
        restaurant_id=session.restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(session)
    return session


def list_platform_settings(db: Session, *, actor: AuthenticatedUser) -> list[PlatformSetting]:
    _ensure_super_admin(actor)
    return list(db.scalars(select(PlatformSetting).order_by(PlatformSetting.key.asc())).all())


def upsert_platform_setting(
    db: Session,
    *,
    key: str,
    payload: PlatformSettingUpsertRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> PlatformSetting:
    _ensure_super_admin(actor)
    clean_key = key.strip().lower()
    setting = db.scalar(select(PlatformSetting).where(PlatformSetting.key == clean_key))
    if setting is None:
        setting = PlatformSetting(
            key=clean_key,
            value=payload.value,
            description=payload.description,
            updated_by_user_id=actor.user.id,
        )
        db.add(setting)
        db.flush()
    else:
        setting.value = payload.value
        if payload.description is not None:
            setting.description = payload.description
        setting.updated_by_user_id = actor.user.id

    record_audit_log(
        db,
        action="saas.setting_updated",
        resource_type="platform_setting",
        resource_id=setting.id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"key": clean_key},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(setting)
    return setting


def list_audit_logs(
    db: Session,
    *,
    actor: AuthenticatedUser,
    restaurant_id: uuid.UUID | None = None,
    limit: int = 100,
) -> list[AuditLog]:
    _ensure_super_admin(actor)
    q = select(AuditLog)
    if restaurant_id is not None:
        q = q.where(AuditLog.restaurant_id == restaurant_id)
    return list(
        db.scalars(q.order_by(AuditLog.created_at.desc()).limit(min(max(limit, 1), 250))).all()
    )
