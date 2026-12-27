import secrets
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_restaurant_access
from app.models.crm import CustomerComplaint, CustomerProfile, LoyaltyTransaction
from app.models.enums import UserRole
from app.modules.crm.schemas import (
    ComplaintCreateRequest,
    CustomerCreateRequest,
    CustomerResponse,
    LoyaltyAdjustRequest,
)


def _ensure_crm_role(actor: AuthenticatedUser) -> None:
    if actor.role not in {UserRole.OWNER, UserRole.MANAGER, UserRole.SUPER_ADMIN}:
        raise AppError(
            message="Customer CRM is restricted to Managers and Owners.",
            status_code=403,
            code="FORBIDDEN",
        )


def _segment(profile: CustomerProfile) -> str:
    if profile.visit_count >= 10 or Decimal(profile.total_spend) >= Decimal("10000.00"):
        return "VIP"
    if profile.visit_count >= 2:
        return "REPEAT"
    return "NEW"


def _to_response(profile: CustomerProfile) -> CustomerResponse:
    return CustomerResponse(
        id=profile.id,
        full_name=profile.full_name,
        phone=profile.phone,
        email=profile.email,
        birth_date=profile.birth_date,
        membership_tier=profile.membership_tier,
        loyalty_points=profile.loyalty_points,
        visit_count=profile.visit_count,
        total_spend=profile.total_spend,
        referral_code=profile.referral_code,
        marketing_consent=profile.marketing_consent,
        segment=_segment(profile),
    )


def create_customer(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    payload: CustomerCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> CustomerResponse:
    _ensure_crm_role(actor)
    assert_restaurant_access(actor, restaurant_id)

    phone = payload.phone.strip()
    dup = db.scalar(
        select(CustomerProfile.id).where(
            CustomerProfile.restaurant_id == restaurant_id,
            CustomerProfile.phone == phone,
        )
    )
    if dup is not None:
        raise AppError(
            message="A customer profile with this phone number already exists.",
            status_code=409,
            code="CUSTOMER_EXISTS",
        )

    profile = CustomerProfile(
        restaurant_id=restaurant_id,
        full_name=payload.full_name.strip(),
        phone=phone,
        email=str(payload.email).lower() if payload.email else None,
        birth_date=payload.birth_date,
        referral_code=f"REF-{secrets.token_hex(4).upper()}",
        marketing_consent=payload.marketing_consent,
        consent_updated_at=datetime.now(UTC) if payload.marketing_consent else None,
    )
    db.add(profile)
    db.flush()
    record_audit_log(
        db,
        action="crm.customer_created",
        resource_type="customer",
        resource_id=profile.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(profile)
    return _to_response(profile)


def list_customers(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    actor: AuthenticatedUser,
    segment: str | None = None,
) -> list[CustomerResponse]:
    _ensure_crm_role(actor)
    assert_restaurant_access(actor, restaurant_id)
    rows = list(
        db.scalars(
            select(CustomerProfile)
            .where(CustomerProfile.restaurant_id == restaurant_id)
            .order_by(CustomerProfile.created_at.desc())
        ).all()
    )
    result = [_to_response(r) for r in rows]
    if segment:
        target = segment.upper()
        result = [r for r in result if r.segment == target]
    return result


def update_marketing_consent(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    customer_id: uuid.UUID,
    marketing_consent: bool,
    actor: AuthenticatedUser,
) -> CustomerResponse:
    _ensure_crm_role(actor)
    assert_restaurant_access(actor, restaurant_id)
    profile = db.scalar(
        select(CustomerProfile).where(
            CustomerProfile.id == customer_id,
            CustomerProfile.restaurant_id == restaurant_id,
        )
    )
    if profile is None:
        raise AppError(message="Customer not found.", status_code=404)
    profile.marketing_consent = marketing_consent
    profile.consent_updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(profile)
    return _to_response(profile)


def adjust_loyalty_points(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    customer_id: uuid.UUID,
    payload: LoyaltyAdjustRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> CustomerResponse:
    _ensure_crm_role(actor)
    assert_restaurant_access(actor, restaurant_id)
    profile = db.scalar(
        select(CustomerProfile).where(
            CustomerProfile.id == customer_id,
            CustomerProfile.restaurant_id == restaurant_id,
        )
    )
    if profile is None:
        raise AppError(message="Customer not found.", status_code=404)

    new_balance = profile.loyalty_points + payload.points_delta
    if new_balance < 0:
        raise AppError(
            message=f"Insufficient loyalty points. Available: {profile.loyalty_points}.",
            status_code=400,
            code="INSUFFICIENT_POINTS",
        )
    profile.loyalty_points = new_balance
    if new_balance >= 1000:
        profile.membership_tier = "GOLD"
    elif new_balance >= 300:
        profile.membership_tier = "SILVER"
    else:
        profile.membership_tier = "STANDARD"

    db.add(
        LoyaltyTransaction(
            restaurant_id=restaurant_id,
            customer_id=profile.id,
            points_delta=payload.points_delta,
            balance_after=new_balance,
            reason=payload.reason.strip(),
        )
    )
    record_audit_log(
        db,
        action="crm.loyalty_adjusted",
        resource_type="customer",
        resource_id=profile.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"delta": payload.points_delta, "balance": new_balance},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(profile)
    return _to_response(profile)


def create_complaint(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    payload: ComplaintCreateRequest,
    actor: AuthenticatedUser,
) -> CustomerComplaint:
    _ensure_crm_role(actor)
    assert_restaurant_access(actor, restaurant_id)
    complaint = CustomerComplaint(
        restaurant_id=restaurant_id,
        branch_id=payload.branch_id,
        customer_id=payload.customer_id,
        subject=payload.subject.strip(),
        description=payload.description.strip(),
        status="OPEN",
    )
    db.add(complaint)
    db.commit()
    db.refresh(complaint)
    return complaint


def resolve_complaint(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    complaint_id: uuid.UUID,
    resolution_note: str,
    actor: AuthenticatedUser,
) -> CustomerComplaint:
    _ensure_crm_role(actor)
    assert_restaurant_access(actor, restaurant_id)
    complaint = db.scalar(
        select(CustomerComplaint).where(
            CustomerComplaint.id == complaint_id,
            CustomerComplaint.restaurant_id == restaurant_id,
        )
    )
    if complaint is None:
        raise AppError(message="Complaint not found.", status_code=404)
    complaint.status = "RESOLVED"
    complaint.resolution_note = resolution_note.strip()
    complaint.resolved_by_user_id = actor.user.id
    db.commit()
    db.refresh(complaint)
    return complaint
