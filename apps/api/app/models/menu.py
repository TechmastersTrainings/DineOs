import uuid
from datetime import UTC, datetime, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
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
from app.models.enums import DietaryType, OrderStatus, ServiceRequestType


class MenuCategory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Menu category (supports subcategories via parent_category_id)."""

    __tablename__ = "menu_categories"

    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parent_category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("menu_categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class MenuItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Text-only digital menu item (strictly no food images in current phases)."""

    __tablename__ = "menu_items"

    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("menu_categories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    base_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    dietary_type: Mapped[DietaryType] = mapped_column(
        Enum(DietaryType, name="dietary_type_enum", native_enum=False, length=16),
        nullable=False,
        default=DietaryType.VEG,
    )
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    is_combo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    available_from: Mapped[time | None] = mapped_column(Time, nullable=True)
    available_until: Mapped[time | None] = mapped_column(Time, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    variants: Mapped[list["MenuItemVariant"]] = relationship(
        back_populates="item",
        cascade="all, delete-orphan",
    )
    addons: Mapped[list["MenuItemAddon"]] = relationship(
        back_populates="item",
        cascade="all, delete-orphan",
    )


class MenuItemVariant(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Portion or style variant for a menu item (e.g. Half / Full)."""

    __tablename__ = "menu_item_variants"

    menu_item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("menu_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    price_delta: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    item: Mapped[MenuItem] = relationship(back_populates="variants")


class MenuItemAddon(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Optional paid add-on / modifier for a menu item."""

    __tablename__ = "menu_item_addons"

    menu_item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("menu_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    item: Mapped[MenuItem] = relationship(back_populates="addons")


class CustomerOrder(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Order placed by a customer via QR session (or staff in Phase 5)."""

    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("restaurant_id", "idempotency_key", name="uq_orders_rest_idem"),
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
    table_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("dining_tables.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    table_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("table_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    order_number: Mapped[str] = mapped_column(String(40), nullable=False, unique=True, index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(96), nullable=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="QR")
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="NORMAL", index=True)
    assigned_waiter_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    cancellation_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    prep_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[OrderStatus] = mapped_column(
        Enum(OrderStatus, name="order_status_enum", native_enum=False, length=20),
        nullable=False,
        default=OrderStatus.PENDING,
        index=True,
    )
    subtotal_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    special_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)

    items: Mapped[list["CustomerOrderItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
    )
    status_history: Mapped[list["OrderStatusHistory"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        order_by="OrderStatusHistory.created_at",
    )


class CustomerOrderItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Line item snapshot preserved immutably at order placement time."""

    __tablename__ = "order_items"

    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    menu_item_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("menu_items.id", ondelete="SET NULL"),
        nullable=True,
    )
    item_name_snapshot: Mapped[str] = mapped_column(String(160), nullable=False)
    variant_name_snapshot: Mapped[str | None] = mapped_column(String(80), nullable=True)
    addons_snapshot_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    served_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    station: Mapped[str] = mapped_column(String(24), nullable=False, default="HOT", index=True)
    prep_status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    special_instructions: Mapped[str | None] = mapped_column(String(255), nullable=True)

    order: Mapped[CustomerOrder] = relationship(back_populates="items")


class ServiceRequest(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Customer QR service request (Call Waiter, Water, Request Bill)."""

    __tablename__ = "service_requests"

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
    table_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("dining_tables.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    table_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("table_sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    request_type: Mapped[ServiceRequestType] = mapped_column(
        Enum(ServiceRequestType, name="service_req_type_enum", native_enum=False, length=20),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="OPEN", index=True)
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)


class CustomerFeedback(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Customer rating & comment attached to a table session."""

    __tablename__ = "customer_feedback"
    __table_args__ = (CheckConstraint("rating >= 1 AND rating <= 5", name="feedback_rating_range"),)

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
    table_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("table_sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str | None] = mapped_column(String(500), nullable=True)


class OrderStatusHistory(Base, UUIDPrimaryKeyMixin):
    """Immutable append-only history of every order status change."""

    __tablename__ = "order_status_history"

    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    to_status: Mapped[str] = mapped_column(String(20), nullable=False)
    changed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        index=True,
    )

    order: Mapped[CustomerOrder] = relationship(back_populates="status_history")
