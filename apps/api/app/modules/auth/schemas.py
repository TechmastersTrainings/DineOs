import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.enums import UserRole


def validate_password_strength(value: str) -> str:
    if len(value) < 10:
        raise ValueError("Password must be at least 10 characters long.")
    if not any(ch.isupper() for ch in value):
        raise ValueError("Password must include at least one uppercase letter.")
    if not any(ch.islower() for ch in value):
        raise ValueError("Password must include at least one lowercase letter.")
    if not any(ch.isdigit() for ch in value):
        raise ValueError("Password must include at least one number.")
    return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class OnboardRestaurantRequest(BaseModel):
    restaurant_name: str = Field(min_length=2, max_length=160)
    cuisine_type: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    branch_name: str = Field(default="Main Branch", min_length=2, max_length=160)
    owner_full_name: str = Field(min_length=2, max_length=160)
    owner_email: EmailStr
    owner_phone: str | None = Field(default=None, max_length=32)
    owner_password: str = Field(min_length=10, max_length=128)

    @field_validator("owner_password")
    @classmethod
    def check_strength(cls, value: str) -> str:
        return validate_password_strength(value)


class RefreshRequest(BaseModel):
    refresh_token: str | None = Field(default=None, min_length=20, max_length=256)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=20, max_length=256)
    new_password: str = Field(min_length=10, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_strength(cls, value: str) -> str:
        return validate_password_strength(value)


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    role: UserRole
    restaurant_id: uuid.UUID | None
    branch_ids: list[uuid.UUID]
    permissions: list[str]
    is_active: bool
    last_login_at: datetime | None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_at: datetime
    user: UserProfileResponse


class MessageResponse(BaseModel):
    message: str


class SessionResponse(BaseModel):
    id: uuid.UUID
    ip_address: str | None
    user_agent: str | None
    created_at: datetime
    expires_at: datetime
    is_current: bool


class LoginHistoryResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID | None
    email_attempted: str
    success: bool
    failure_reason: str | None
    ip_address: str | None
    user_agent: str | None
    created_at: datetime
