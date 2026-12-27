import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, get_current_user
from app.modules.saas.schemas import (
    AuditLogItemResponse,
    PlanCreateRequest,
    PlanResponse,
    PlanUpdateRequest,
    PlatformMetricsResponse,
    PlatformSettingResponse,
    PlatformSettingUpsertRequest,
    RestaurantStatusRequest,
    RestaurantUsageResponse,
    SubscriptionAssignRequest,
    SubscriptionPaymentCreateRequest,
    SubscriptionPaymentResponse,
    SubscriptionRenewRequest,
    SubscriptionResponse,
    SupportAccessCreateRequest,
    SupportAccessResponse,
    SupportTicketCreateRequest,
    SupportTicketResponse,
    SupportTicketUpdateRequest,
)
from app.modules.saas.service import (
    assign_subscription,
    create_plan,
    create_support_access_session,
    create_support_ticket,
    get_platform_metrics,
    get_restaurant_usage,
    get_subscription,
    list_all_support_tickets,
    list_audit_logs,
    list_my_support_tickets,
    list_plans,
    list_platform_settings,
    list_subscription_payments,
    list_support_access_sessions,
    record_subscription_payment,
    renew_subscription,
    revoke_support_access_session,
    set_restaurant_status,
    update_plan,
    update_support_ticket,
    upsert_platform_setting,
)

saas_admin_router = APIRouter(prefix="/admin/saas", tags=["super-admin-saas"])
support_router = APIRouter(prefix="/support", tags=["support"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@saas_admin_router.post("/plans", response_model=PlanResponse, status_code=status.HTTP_201_CREATED)
def create_plan_route(
    payload: PlanCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> PlanResponse:
    return create_plan(db, payload=payload, actor=actor, ip_address=_client_ip(request))


@saas_admin_router.get("/plans", response_model=list[PlanResponse])
def list_plans_route(
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> list[PlanResponse]:
    return list_plans(db, actor=actor)


@saas_admin_router.patch("/plans/{plan_id}", response_model=PlanResponse)
def update_plan_route(
    plan_id: uuid.UUID,
    payload: PlanUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> PlanResponse:
    return update_plan(
        db, plan_id=plan_id, payload=payload, actor=actor, ip_address=_client_ip(request)
    )


@saas_admin_router.put(
    "/restaurants/{restaurant_id}/subscription",
    response_model=SubscriptionResponse,
)
def assign_subscription_route(
    restaurant_id: uuid.UUID,
    payload: SubscriptionAssignRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> SubscriptionResponse:
    return assign_subscription(
        db,
        restaurant_id=restaurant_id,
        payload=payload,
        actor=actor,
        ip_address=_client_ip(request),
    )


@saas_admin_router.get(
    "/restaurants/{restaurant_id}/subscription",
    response_model=SubscriptionResponse,
)
def get_subscription_route(
    restaurant_id: uuid.UUID,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> SubscriptionResponse:
    return get_subscription(db, restaurant_id=restaurant_id, actor=actor)


@saas_admin_router.post(
    "/restaurants/{restaurant_id}/subscription/renew",
    response_model=SubscriptionResponse,
)
def renew_subscription_route(
    restaurant_id: uuid.UUID,
    payload: SubscriptionRenewRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> SubscriptionResponse:
    return renew_subscription(
        db,
        restaurant_id=restaurant_id,
        days=payload.days,
        actor=actor,
        ip_address=_client_ip(request),
    )


@saas_admin_router.post(
    "/restaurants/{restaurant_id}/payments",
    response_model=SubscriptionPaymentResponse,
    status_code=status.HTTP_201_CREATED,
)
def record_payment_route(
    restaurant_id: uuid.UUID,
    payload: SubscriptionPaymentCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> SubscriptionPaymentResponse:
    return record_subscription_payment(
        db,
        restaurant_id=restaurant_id,
        payload=payload,
        actor=actor,
        ip_address=_client_ip(request),
    )


@saas_admin_router.get("/payments", response_model=list[SubscriptionPaymentResponse])
def list_payments_route(
    restaurant_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> list[SubscriptionPaymentResponse]:
    return list_subscription_payments(db, actor=actor, restaurant_id=restaurant_id)


@saas_admin_router.post("/restaurants/{restaurant_id}/status")
def set_restaurant_status_route(
    restaurant_id: uuid.UUID,
    payload: RestaurantStatusRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, object]:
    return set_restaurant_status(
        db,
        restaurant_id=restaurant_id,
        payload=payload,
        actor=actor,
        ip_address=_client_ip(request),
    )


@saas_admin_router.get(
    "/restaurants/{restaurant_id}/usage",
    response_model=RestaurantUsageResponse,
)
def get_usage_route(
    restaurant_id: uuid.UUID,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> RestaurantUsageResponse:
    return get_restaurant_usage(db, restaurant_id=restaurant_id, actor=actor)


@saas_admin_router.get("/metrics", response_model=PlatformMetricsResponse)
def get_metrics_route(
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> PlatformMetricsResponse:
    return get_platform_metrics(db, actor=actor)


@saas_admin_router.get("/tickets", response_model=list[SupportTicketResponse])
def list_all_tickets_route(
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> list[SupportTicketResponse]:
    return list_all_support_tickets(db, actor=actor)


@saas_admin_router.patch("/tickets/{ticket_id}", response_model=SupportTicketResponse)
def update_ticket_route(
    ticket_id: uuid.UUID,
    payload: SupportTicketUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> SupportTicketResponse:
    return update_support_ticket(
        db,
        ticket_id=ticket_id,
        payload=payload,
        actor=actor,
        ip_address=_client_ip(request),
    )


@saas_admin_router.post(
    "/support-access",
    response_model=SupportAccessResponse,
    status_code=status.HTTP_201_CREATED,
)
def grant_support_access_route(
    payload: SupportAccessCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> SupportAccessResponse:
    return create_support_access_session(
        db, payload=payload, actor=actor, ip_address=_client_ip(request)
    )


@saas_admin_router.get("/support-access", response_model=list[SupportAccessResponse])
def list_support_access_route(
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> list[SupportAccessResponse]:
    return list_support_access_sessions(db, actor=actor)


@saas_admin_router.post(
    "/support-access/{session_id}/revoke",
    response_model=SupportAccessResponse,
)
def revoke_support_access_route(
    session_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> SupportAccessResponse:
    return revoke_support_access_session(
        db, session_id=session_id, actor=actor, ip_address=_client_ip(request)
    )


@saas_admin_router.get("/settings", response_model=list[PlatformSettingResponse])
def list_settings_route(
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> list[PlatformSettingResponse]:
    return list_platform_settings(db, actor=actor)


@saas_admin_router.put("/settings/{key}", response_model=PlatformSettingResponse)
def upsert_setting_route(
    key: str,
    payload: PlatformSettingUpsertRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> PlatformSettingResponse:
    return upsert_platform_setting(
        db, key=key, payload=payload, actor=actor, ip_address=_client_ip(request)
    )


@saas_admin_router.get("/audit-logs", response_model=list[AuditLogItemResponse])
def list_audit_logs_route(
    restaurant_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=250),
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> list[AuditLogItemResponse]:
    return list_audit_logs(db, actor=actor, restaurant_id=restaurant_id, limit=limit)


@support_router.post(
    "/tickets",
    response_model=SupportTicketResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_ticket_route(
    payload: SupportTicketCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> SupportTicketResponse:
    return create_support_ticket(db, payload=payload, actor=actor, ip_address=_client_ip(request))


@support_router.get("/tickets", response_model=list[SupportTicketResponse])
def list_my_tickets_route(
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
) -> list[SupportTicketResponse]:
    return list_my_support_tickets(db, actor=actor)
