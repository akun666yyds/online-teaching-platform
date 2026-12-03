"""密码哈希与 JWT 签发 / 校验。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from app.config import settings

ACCESS = "access"
REFRESH = "refresh"


def _pw_bytes(password: str) -> bytes:
    return password.encode("utf-8")[:72]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_pw_bytes(password), bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_pw_bytes(password), password_hash.encode("ascii"))
    except (ValueError, TypeError):
        return False


def create_token(user_id: int, token_version: int, token_type: str = ACCESS) -> str:
    now = datetime.now(timezone.utc)
    if token_type == ACCESS:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    else:
        expire = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "ver": token_version,
        "typ": token_type,
        "iat": now,
        "exp": expire,
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str, expected_type: str = ACCESS) -> dict[str, Any]:
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise ValueError("TOKEN_EXPIRED") from exc
    except jwt.InvalidTokenError as exc:
        raise ValueError("TOKEN_INVALID") from exc
    if payload.get("typ") != expected_type:
        raise ValueError("TOKEN_TYPE_MISMATCH")
    if not payload.get("sub") or payload.get("ver") is None:
        raise ValueError("TOKEN_INVALID")
    return payload
