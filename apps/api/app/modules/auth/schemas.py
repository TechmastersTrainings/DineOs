import uuid
from pydantic import BaseModel, EmailStr, Field


class OnboardingRequest(BaseModel):
    restaurant_name: str = Field(min_length=2, max_length=160)
    branch_name: str = Field(default="Main Branch", min_length=2, max_length=160)
    branch_city: str | None = Field(default=None, max_length=80)
    owner_name: str = Field(min_length=2, max_length=160)
    owner_email: EmailStr
    owner_phone: str | None = Field(default=None, max_length=32)
    password: str = Field(min_length=8, max_length=128)
    gstin: str | None = Field(default=None, max_length=32)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    portal: str | None = Field(default=None, pattern="^(ADMIN|WAITER|KITCHEN|CASHIER)$")


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: uuid.UUID
    full_name: str
    email: EmailStr
    role: str
    restaurant_id: uuid.UUID | None
    branch_ids: list[uuid.UUID]
    permissions: list[str]
