import uuid
from datetime import date, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Restaurant(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Multi-tenant restaurant entity with full profile, GST, tax, and operating settings."""

    __tablename__ = "restaurants"

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False, unique=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Profile
    legal_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    cuisine_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    website: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Business contact & address
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    address_line1: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address_line2: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    country: Mapped[str] = mapped_column(String(100), nullable=False, default="India")

    # GST configuration
    gst_registered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    gstin: Mapped[str | None] = mapped_column(String(15), nullable=True)
    gst_state_code: Mapped[str | None] = mapped_column(String(2), nullable=True)

    # Locale (restaurant-aware)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Kolkata")

    # Service charge configuration
    service_charge_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    service_charge_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    service_charge_taxable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Tax configuration
    cgst_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        nullable=False,
        default=Decimal("2.50"),
    )
    sgst_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        nullable=False,
        default=Decimal("2.50"),
    )
    igst_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    prices_include_tax: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Operating settings
    upi_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    accepts_qr_ordering: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    accepts_takeaway: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    accepts_delivery: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    auto_accept_orders: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    order_number_prefix: Mapped[str] = mapped_column(String(12), nullable=False, default="ORD")

    branches: Mapped[list["Branch"]] = relationship(
        back_populates="restaurant",
        cascade="all, delete-orphan",
    )


class Branch(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Restaurant branch belonging strictly to one restaurant."""

    __tablename__ = "branches"
    __table_args__ = (UniqueConstraint("restaurant_id", "code", name="uq_branches_rest_code"),)

    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address_line1: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address_line2: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    timezone_override: Mapped[str | None] = mapped_column(String(64), nullable=True)
    currency_override: Mapped[str | None] = mapped_column(String(3), nullable=True)
    seating_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    restaurant: Mapped[Restaurant] = relationship(back_populates="branches")
    business_hours: Mapped[list["BranchBusinessHours"]] = relationship(
        back_populates="branch",
        cascade="all, delete-orphan",
    )
    holidays: Mapped[list["BranchHoliday"]] = relationship(
        back_populates="branch",
        cascade="all, delete-orphan",
    )
    floors: Mapped[list["Floor"]] = relationship(
        back_populates="branch",
        cascade="all, delete-orphan",
    )


class BranchBusinessHours(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-weekday opening and closing hours for a branch (0=Monday .. 6=Sunday)."""

    __tablename__ = "branch_business_hours"
    __table_args__ = (
        UniqueConstraint("branch_id", "day_of_week", name="uq_branch_hours_day"),
        CheckConstraint("day_of_week >= 0 AND day_of_week <= 6", name="day_of_week_range"),
    )

    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("branches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)
    open_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    close_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    is_closed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    branch: Mapped[Branch] = relationship(back_populates="business_hours")


class BranchHoliday(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Holiday closure or special hours entry for a branch."""

    __tablename__ = "branch_holidays"
    __table_args__ = (UniqueConstraint("branch_id", "holiday_date", name="uq_branch_holiday_date"),)

    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("branches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    holiday_date: Mapped[date] = mapped_column(Date, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_closed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    open_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    close_time: Mapped[time | None] = mapped_column(Time, nullable=True)

    branch: Mapped[Branch] = relationship(back_populates="holidays")


class Floor(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Floor / seating zone within a branch (foundation for Phase 3 Table & QR management)."""

    __tablename__ = "floors"
    __table_args__ = (UniqueConstraint("branch_id", "name", name="uq_floors_branch_name"),)

    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("branches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    floor_number: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    seating_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    branch: Mapped[Branch] = relationship(back_populates="floors")
