from enum import StrEnum


class UserRole(StrEnum):
    """Locked login portals for DineOS. Do not add extra login portals."""

    OWNER = "OWNER"
    MANAGER = "MANAGER"
    WAITER = "WAITER"
    SUPER_ADMIN = "SUPER_ADMIN"


class TableStatus(StrEnum):
    """Locked dining table operational states."""

    AVAILABLE = "AVAILABLE"
    OCCUPIED = "OCCUPIED"
    RESERVED = "RESERVED"
    BILL_REQUESTED = "BILL_REQUESTED"
    PAYMENT_PENDING = "PAYMENT_PENDING"
    CLEANING = "CLEANING"


class DietaryType(StrEnum):
    VEG = "VEG"
    NON_VEG = "NON_VEG"
    JAIN = "JAIN"
    EGG = "EGG"
    VEGAN = "VEGAN"


class OrderStatus(StrEnum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    PREPARING = "PREPARING"
    READY = "READY"
    SERVED = "SERVED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class ServiceRequestType(StrEnum):
    WAITER = "WAITER"
    WATER = "WATER"
    BILL = "BILL"
