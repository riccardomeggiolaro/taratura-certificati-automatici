from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import bcrypt
import jwt

from .config import get_settings


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str | None) -> bool:
    if not hashed:
        return False
    return bcrypt.checkpw(password.encode(), hashed.encode())


def create_token(subject: str, kind: Literal["access", "refresh"], extra: dict[str, Any] | None = None) -> str:
    s = get_settings()
    now = datetime.now(UTC)
    exp = now + (timedelta(minutes=s.access_token_minutes) if kind == "access" else timedelta(days=s.refresh_token_days))
    payload = {"sub": subject, "type": kind, "iat": now, "exp": exp, **(extra or {})}
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)


def decode_token(token: str, expected: Literal["access", "refresh"]) -> dict[str, Any]:
    s = get_settings()
    payload = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
    if payload.get("type") != expected:
        raise jwt.InvalidTokenError("Tipo di token non valido")
    return payload
