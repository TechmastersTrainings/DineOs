import uuid

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models.enums import UserRole
from app.modules.auth.schemas import validate_password_strength


class CreateUserRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=32)
    password: str = Field(min_length=10, max_length=128)
    role: UserRole
    restaurant_id: uuid.UUID | None = None
    branch_ids: list[uuid.UUID] = Field(default_factory=list)

    @field_validator("password")
    @classmethod
    def check_strength(cls, value: str) -> str:
        return validate_password_strength(value)


class UpdateUserRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=32)
    role: UserRole | None = None
    branch_ids: list[uuid.UUID] | None = None
