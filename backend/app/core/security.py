from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher, exceptions

from app.core.config import settings

password_hasher = PasswordHasher()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return password_hasher.verify(hashed_password, plain_password)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False


def get_password_hash(password: str) -> str:
    return password_hasher.hash(password)


def create_access_token(
    data: dict[str, Any], expire_delta: timedelta | None = None
) -> str:
    to_encode = data.copy()
    if expire_delta:
        expire = datetime.now(UTC) + expire_delta
    else:
        expire = datetime.now(UTC) + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
    to_encode.update({"exp": expire})
    # pyjwt's key parameter includes an optional cryptography type that is Unknown
    # when cryptography is not installed (we only use HS256).
    encoded_jwt: str = jwt.encode(  # type: ignore[reportUnknownMemberType]
        to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )
    return encoded_jwt


def decode_token(token: str) -> str | None:
    try:
        payload: dict[str, Any] = jwt.decode(  # type: ignore[reportUnknownMemberType]
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        sub = payload.get("sub")
        return sub if isinstance(sub, str) else None
    except jwt.PyJWTError:
        return None
