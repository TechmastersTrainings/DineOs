"""SQLAlchemy DeclarativeBase, shared mixins, and registered domain models."""

from app.models.auth import (
    AuditLog,
    LoginHistory,
    PasswordResetToken,
    User,
    UserBranchAssignment,
    UserSession,
)
from app.models.automation import AutomationExecution, AutomationRule
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.billing import CashClosing, Invoice, PaymentRecord, RefundRecord
from app.models.crm import CustomerComplaint, CustomerProfile, LoyaltyTransaction
from app.models.employees import AttendanceRecord, LeaveRequest, ShiftSchedule
from app.models.enums import (
    DietaryType,
    OrderStatus,
    ServiceRequestType,
    TableStatus,
    UserRole,
)
from app.models.finance import ExpenseEntry
from app.models.inventory import Ingredient, RecipeIngredient, StockMovement
from app.models.menu import (
    CustomerFeedback,
    CustomerOrder,
    CustomerOrderItem,
    MenuCategory,
    MenuItem,
    MenuItemAddon,
    MenuItemVariant,
    OrderStatusHistory,
    ServiceRequest,
)
from app.models.notifications import NotificationPreference, NotificationRecord
from app.models.purchases import PurchaseOrder, PurchaseOrderItem, Supplier
from app.models.saas import (
    PlatformSetting,
    RestaurantSubscription,
    SubscriptionPayment,
    SubscriptionPlan,
    SupportAccessSession,
    SupportTicket,
)
from app.models.tables import DiningTable, TableReservation, TableSession
from app.models.tenant import (
    Branch,
    BranchBusinessHours,
    BranchHoliday,
    Floor,
    Restaurant,
)

__all__ = [
    "AuditLog",
    "AttendanceRecord",
    "AutomationExecution",
    "AutomationRule",
    "Base",
    "Branch",
    "BranchBusinessHours",
    "BranchHoliday",
    "CashClosing",
    "CustomerComplaint",
    "CustomerFeedback",
    "CustomerOrder",
    "CustomerOrderItem",
    "CustomerProfile",
    "DietaryType",
    "DiningTable",
    "ExpenseEntry",
    "Floor",
    "Ingredient",
    "Invoice",
    "LeaveRequest",
    "LoginHistory",
    "LoyaltyTransaction",
    "MenuCategory",
    "MenuItem",
    "MenuItemAddon",
    "MenuItemVariant",
    "NotificationPreference",
    "NotificationRecord",
    "OrderStatus",
    "OrderStatusHistory",
    "PasswordResetToken",
    "PaymentRecord",
    "PlatformSetting",
    "PurchaseOrder",
    "PurchaseOrderItem",
    "RecipeIngredient",
    "RefundRecord",
    "Restaurant",
    "RestaurantSubscription",
    "ServiceRequest",
    "ServiceRequestType",
    "ShiftSchedule",
    "StockMovement",
    "SubscriptionPayment",
    "SubscriptionPlan",
    "Supplier",
    "SupportAccessSession",
    "SupportTicket",
    "TableReservation",
    "TableSession",
    "TableStatus",
    "TimestampMixin",
    "UUIDPrimaryKeyMixin",
    "User",
    "UserBranchAssignment",
    "UserRole",
    "UserSession",
]
