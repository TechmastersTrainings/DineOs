import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Hash a password using Argon2id (via pwdlib recommended defaults)."""
    return password_hasher.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a password in constant time against an Argon2id hash."""
    return password_hasher.verify(plain_password, password_hash)


def hash_opaque_token(token: str) -> str:
    """Hash high-entropy refresh/reset tokens with SHA-256 before DB storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_opaque_token() -> str:
    """Generate a cryptographically secure, unguessable token."""
    return secrets.token_urlsafe(48)


def create_access_token(
    *,
    user_id: uuid.UUID,
    role: str,
    restaurant_id: uuid.UUID | None,
    branch_ids: list[uuid.UUID],
    session_id: uuid.UUID,
) -> tuple[str, datetime]:
    """Create a short-lived signed JWT access token."""
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "restaurant_id": str(restaurant_id) if restaurant_id else None,
        "branch_ids": [str(bid) for bid in branch_ids],
        "sid": str(session_id),
        "jti": uuid.uuid4().hex,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, expires_at


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["sub", "role", "sid", "type", "exp", "iat"]},
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type.")
    return payload
