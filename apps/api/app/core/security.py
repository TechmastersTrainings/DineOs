import asyncio
from datetime import UTC, datetime, timedelta
import hashlib
import secrets
import uuid

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import get_settings

password_hasher = PasswordHash((Argon2Hasher(time_cost=1, memory_cost=8192, parallelism=1),))


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return password_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    return password_hasher.verify(plain_password, hashed_password)


async def hash_password_async(password: str) -> str:
    """Hash a plaintext password off the asyncio event loop."""
    return await asyncio.to_thread(hash_password, password)


async def verify_password_async(plain_password: str, hashed_password: str) -> bool:
    """Verify a password off the asyncio event loop."""
    return await asyncio.to_thread(verify_password, plain_password, hashed_password)


def create_access_token(
    *,
    user_id: uuid.UUID,
    role: str,
    restaurant_id: uuid.UUID | None,
    branch_ids: list[uuid.UUID],
    permissions: list[str],
) -> str:
    """Create a short-lived signed JWT access token."""
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "role": role,
        "restaurant_id": str(restaurant_id) if restaurant_id else None,
        "branch_ids": [str(b) for b in branch_ids],
        "permissions": permissions,
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
        "type": "access",
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return payload


def generate_refresh_token() -> str:
    """Generate a cryptographically random opaque refresh token."""
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    """SHA-256 hash for refresh token storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
