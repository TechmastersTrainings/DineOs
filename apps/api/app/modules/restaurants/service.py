import re
import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_branch_access, assert_restaurant_access
from app.models.enums import UserRole
from app.models.tenant import (
    Branch,
    BranchBusinessHours,
    BranchHoliday,
    Floor,
    Restaurant,
)
from app.modules.restaurants.schemas import (
    BranchCreateRequest,
    BranchUpdateRequest,
    BusinessHoursUpdateRequest,
    FloorCreateRequest,
    FloorUpdateRequest,
    HolidayCreateRequest,
    RestaurantCreateRequest,
    RestaurantUpdateRequest,
)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower().strip()).strip("-")
    return slug or f"restaurant-{uuid.uuid4().hex[:8]}"


def _get_restaurant_or_404(db: Session, restaurant_id: uuid.UUID) -> Restaurant:
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise AppError(
            message="Restaurant not found.",
            status_code=404,
            code="RESTAURANT_NOT_FOUND",
        )
    return restaurant


def _get_branch_or_404(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
) -> Branch:
    branch = db.scalar(
        select(Branch).where(Branch.id == branch_id, Branch.restaurant_id == restaurant_id)
    )
    if branch is None:
        raise AppError(message="Branch not found.", status_code=404, code="BRANCH_NOT_FOUND")
    return branch


def create_restaurant(
    db: Session,
    *,
    payload: RestaurantCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> Restaurant:
    if actor.role != UserRole.SUPER_ADMIN:
        raise AppError(
            message="Only Techmasters Super Admin can onboard new restaurants.",
            status_code=403,
            code="FORBIDDEN",
        )

    base_slug = _slugify(payload.slug or payload.name)
    slug = base_slug
    counter = 1
    while db.scalar(select(Restaurant.id).where(Restaurant.slug == slug)) is not None:
        counter += 1
        slug = f"{base_slug}-{counter}"

    restaurant = Restaurant(
        name=payload.name.strip(),
        slug=slug,
        legal_name=payload.legal_name.strip() if payload.legal_name else None,
        cuisine_type=payload.cuisine_type.strip() if payload.cuisine_type else None,
        contact_email=str(payload.contact_email).lower() if payload.contact_email else None,
        contact_phone=payload.contact_phone.strip() if payload.contact_phone else None,
        city=payload.city.strip() if payload.city else None,
        state=payload.state.strip() if payload.state else None,
        country=payload.country.strip(),
        currency_code=payload.currency_code,
        timezone=payload.timezone,
    )
    db.add(restaurant)
    db.flush()

    record_audit_log(
        db,
        action="restaurants.create",
        resource_type="restaurant",
        resource_id=restaurant.id,
        restaurant_id=restaurant.id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"slug": restaurant.slug},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(restaurant)
    return restaurant


def list_restaurants(db: Session, *, actor: AuthenticatedUser) -> list[Restaurant]:
    query = select(Restaurant).order_by(Restaurant.created_at.desc())
    if actor.role != UserRole.SUPER_ADMIN:
        query = query.where(Restaurant.id == actor.restaurant_id)
    return list(db.scalars(query).all())


def get_restaurant(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> Restaurant:
    assert_restaurant_access(actor, restaurant_id)
    return _get_restaurant_or_404(db, restaurant_id)


def update_restaurant(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    payload: RestaurantUpdateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> Restaurant:
    if actor.role not in {UserRole.OWNER, UserRole.SUPER_ADMIN}:
        raise AppError(
            message="Only restaurant owners or Super Admin can update restaurant settings.",
            status_code=403,
            code="FORBIDDEN",
        )
    assert_restaurant_access(actor, restaurant_id)
    restaurant = _get_restaurant_or_404(db, restaurant_id)

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        if field == "contact_email" and value is not None:
            value = str(value).lower()
        setattr(restaurant, field, value)

    record_audit_log(
        db,
        action="restaurants.update",
        resource_type="restaurant",
        resource_id=restaurant.id,
        restaurant_id=restaurant.id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"fields": sorted(updates.keys())},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(restaurant)
    return restaurant


def set_restaurant_status(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    is_active: bool,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> Restaurant:
    if actor.role != UserRole.SUPER_ADMIN:
        raise AppError(
            message="Only Techmasters Super Admin can change restaurant status.",
            status_code=403,
            code="FORBIDDEN",
        )
    restaurant = _get_restaurant_or_404(db, restaurant_id)
    restaurant.is_active = is_active
    record_audit_log(
        db,
        action="restaurants.activate" if is_active else "restaurants.suspend",
        resource_type="restaurant",
        resource_id=restaurant.id,
        restaurant_id=restaurant.id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(restaurant)
    return restaurant


def create_branch(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    payload: BranchCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> Branch:
    if actor.role not in {UserRole.OWNER, UserRole.SUPER_ADMIN}:
        raise AppError(
            message="Only restaurant owners or Super Admin can create branches.",
            status_code=403,
            code="FORBIDDEN",
        )
    assert_restaurant_access(actor, restaurant_id)
    _get_restaurant_or_404(db, restaurant_id)

    duplicate = db.scalar(
        select(Branch.id).where(
            Branch.restaurant_id == restaurant_id,
            Branch.code == payload.code,
        )
    )
    if duplicate is not None:
        raise AppError(
            message=f"Branch code '{payload.code}' already exists for this restaurant.",
            status_code=409,
            code="BRANCH_CODE_EXISTS",
        )

    branch = Branch(
        restaurant_id=restaurant_id,
        name=payload.name.strip(),
        code=payload.code,
        phone=payload.phone.strip() if payload.phone else None,
        email=str(payload.email).lower() if payload.email else None,
        address_line1=payload.address_line1.strip() if payload.address_line1 else None,
        address_line2=payload.address_line2.strip() if payload.address_line2 else None,
        city=payload.city.strip() if payload.city else None,
        state=payload.state.strip() if payload.state else None,
        postal_code=payload.postal_code.strip() if payload.postal_code else None,
        timezone_override=payload.timezone_override,
        currency_override=payload.currency_override,
        seating_capacity=payload.seating_capacity,
    )
    db.add(branch)
    db.flush()

    record_audit_log(
        db,
        action="branches.create",
        resource_type="branch",
        resource_id=branch.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"code": branch.code},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(branch)
    return branch


def list_branches(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> list[Branch]:
    assert_restaurant_access(actor, restaurant_id)
    query = (
        select(Branch)
        .where(Branch.restaurant_id == restaurant_id)
        .order_by(Branch.created_at.asc())
    )
    if actor.role in {UserRole.MANAGER, UserRole.WAITER}:
        if not actor.branch_ids:
            return []
        query = query.where(Branch.id.in_(actor.branch_ids))
    return list(db.scalars(query).all())


def get_branch(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> Branch:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    return _get_branch_or_404(db, restaurant_id=restaurant_id, branch_id=branch_id)


def update_branch(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: BranchUpdateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> Branch:
    if actor.role not in {UserRole.OWNER, UserRole.SUPER_ADMIN}:
        raise AppError(
            message="Only restaurant owners or Super Admin can update branch settings.",
            status_code=403,
            code="FORBIDDEN",
        )
    assert_restaurant_access(actor, restaurant_id)
    branch = _get_branch_or_404(db, restaurant_id=restaurant_id, branch_id=branch_id)

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        if field == "email" and value is not None:
            value = str(value).lower()
        setattr(branch, field, value)

    record_audit_log(
        db,
        action="branches.update",
        resource_type="branch",
        resource_id=branch.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"fields": sorted(updates.keys())},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(branch)
    return branch


def get_branch_hours(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> list[BranchBusinessHours]:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    _get_branch_or_404(db, restaurant_id=restaurant_id, branch_id=branch_id)
    return list(
        db.scalars(
            select(BranchBusinessHours)
            .where(
                BranchBusinessHours.restaurant_id == restaurant_id,
                BranchBusinessHours.branch_id == branch_id,
            )
            .order_by(BranchBusinessHours.day_of_week.asc())
        ).all()
    )


def set_branch_hours(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: BusinessHoursUpdateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> list[BranchBusinessHours]:
    if actor.role == UserRole.WAITER:
        raise AppError(
            message="Waiters cannot modify business hours.",
            status_code=403,
            code="FORBIDDEN",
        )
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    _get_branch_or_404(db, restaurant_id=restaurant_id, branch_id=branch_id)

    seen_days: set[int] = set()
    for entry in payload.hours:
        if entry.day_of_week in seen_days:
            raise AppError(
                message="Duplicate day_of_week entry in business hours.",
                status_code=400,
                code="DUPLICATE_DAY",
            )
        seen_days.add(entry.day_of_week)

    db.execute(
        delete(BranchBusinessHours).where(
            BranchBusinessHours.restaurant_id == restaurant_id,
            BranchBusinessHours.branch_id == branch_id,
        )
    )
    created: list[BranchBusinessHours] = []
    for entry in payload.hours:
        row = BranchBusinessHours(
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            day_of_week=entry.day_of_week,
            open_time=None if entry.is_closed else entry.open_time,
            close_time=None if entry.is_closed else entry.close_time,
            is_closed=entry.is_closed,
        )
        db.add(row)
        created.append(row)

    record_audit_log(
        db,
        action="branches.hours_updated",
        resource_type="branch",
        resource_id=branch_id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    return sorted(created, key=lambda r: r.day_of_week)


def list_holidays(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> list[BranchHoliday]:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    _get_branch_or_404(db, restaurant_id=restaurant_id, branch_id=branch_id)
    return list(
        db.scalars(
            select(BranchHoliday)
            .where(
                BranchHoliday.restaurant_id == restaurant_id,
                BranchHoliday.branch_id == branch_id,
            )
            .order_by(BranchHoliday.holiday_date.asc())
        ).all()
    )


def create_holiday(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: HolidayCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> BranchHoliday:
    if actor.role == UserRole.WAITER:
        raise AppError(
            message="Waiters cannot manage holidays.",
            status_code=403,
            code="FORBIDDEN",
        )
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    _get_branch_or_404(db, restaurant_id=restaurant_id, branch_id=branch_id)

    duplicate = db.scalar(
        select(BranchHoliday.id).where(
            BranchHoliday.branch_id == branch_id,
            BranchHoliday.holiday_date == payload.holiday_date,
        )
    )
    if duplicate is not None:
        raise AppError(
            message="A holiday entry already exists for this date.",
            status_code=409,
            code="HOLIDAY_EXISTS",
        )

    holiday = BranchHoliday(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        holiday_date=payload.holiday_date,
        name=payload.name.strip(),
        is_closed=payload.is_closed,
        open_time=None if payload.is_closed else payload.open_time,
        close_time=None if payload.is_closed else payload.close_time,
    )
    db.add(holiday)
    db.flush()
    record_audit_log(
        db,
        action="branches.holiday_created",
        resource_type="branch_holiday",
        resource_id=holiday.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(holiday)
    return holiday


def delete_holiday(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    holiday_id: uuid.UUID,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> None:
    if actor.role == UserRole.WAITER:
        raise AppError(
            message="Waiters cannot delete holidays.",
            status_code=403,
            code="FORBIDDEN",
        )
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    holiday = db.scalar(
        select(BranchHoliday).where(
            BranchHoliday.id == holiday_id,
            BranchHoliday.branch_id == branch_id,
            BranchHoliday.restaurant_id == restaurant_id,
        )
    )
    if holiday is None:
        raise AppError(message="Holiday not found.", status_code=404, code="HOLIDAY_NOT_FOUND")
    db.delete(holiday)
    record_audit_log(
        db,
        action="branches.holiday_deleted",
        resource_type="branch_holiday",
        resource_id=holiday_id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()


def create_floor(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: FloorCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> Floor:
    if actor.role == UserRole.WAITER:
        raise AppError(
            message="Waiters cannot configure floors.",
            status_code=403,
            code="FORBIDDEN",
        )
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    _get_branch_or_404(db, restaurant_id=restaurant_id, branch_id=branch_id)

    duplicate = db.scalar(
        select(Floor.id).where(
            Floor.branch_id == branch_id,
            Floor.name == payload.name.strip(),
        )
    )
    if duplicate is not None:
        raise AppError(
            message="A floor with this name already exists in the branch.",
            status_code=409,
            code="FLOOR_EXISTS",
        )

    floor = Floor(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        name=payload.name.strip(),
        floor_number=payload.floor_number,
        seating_capacity=payload.seating_capacity,
        description=payload.description.strip() if payload.description else None,
    )
    db.add(floor)
    db.flush()
    record_audit_log(
        db,
        action="floors.create",
        resource_type="floor",
        resource_id=floor.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(floor)
    return floor


def list_floors(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> list[Floor]:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    _get_branch_or_404(db, restaurant_id=restaurant_id, branch_id=branch_id)
    return list(
        db.scalars(
            select(Floor)
            .where(Floor.restaurant_id == restaurant_id, Floor.branch_id == branch_id)
            .order_by(Floor.floor_number.asc(), Floor.name.asc())
        ).all()
    )


def update_floor(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    floor_id: uuid.UUID,
    payload: FloorUpdateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> Floor:
    if actor.role == UserRole.WAITER:
        raise AppError(
            message="Waiters cannot modify floors.",
            status_code=403,
            code="FORBIDDEN",
        )
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    floor = db.scalar(
        select(Floor).where(
            Floor.id == floor_id,
            Floor.branch_id == branch_id,
            Floor.restaurant_id == restaurant_id,
        )
    )
    if floor is None:
        raise AppError(message="Floor not found.", status_code=404, code="FLOOR_NOT_FOUND")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(floor, field, value)

    record_audit_log(
        db,
        action="floors.update",
        resource_type="floor",
        resource_id=floor.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(floor)
    return floor
