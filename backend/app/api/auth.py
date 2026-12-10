from datetime import timedelta
from typing import Annotated, Any

import asyncpg
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status

from app.core.config import settings
from app.core.database import db
from app.core.security import (
    create_access_token,
    decode_token,
    get_password_hash,
    verify_password,
)
from app.schemas.user import LoginRequest, RegisterRequest, User

router = APIRouter(prefix="/auth", tags=["auth"])


def _cookie_generator(access_token: str | None = None) -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "key": "access_token",
        "httponly": True,
        "secure": settings.AUTH_COOKIE_SECURE,
        "samesite": "lax",
    }
    if access_token is not None:
        defaults["value"] = access_token
        defaults["max_age"] = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    return defaults


async def authenticate_user(
    username: str, password: str, conn: asyncpg.Connection
) -> User | None:

    user_record = await conn.fetchrow(
        "SELECT * FROM users WHERE username = $1", username
    )
    if user_record is None:
        return None
    if user_record["disabled"]:
        return None
    if not verify_password(password, user_record["hashed_password"]):
        return None
    return User(**dict(user_record))


async def get_current_user(
    conn: Annotated[asyncpg.Connection, Depends(db.acquire)],
    access_token: Annotated[str | None, Cookie()] = None,
) -> User:
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not authenticated",
        )
    username = decode_token(access_token)
    if username is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bad token",
        )
    user_record = await conn.fetchrow(
        "SELECT * FROM users WHERE username = $1", username
    )
    if user_record is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    if user_record["disabled"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled"
        )
    return User(**dict(user_record))


@router.post("/login", status_code=status.HTTP_200_OK)
async def login_for_token(
    response: Response,
    form_data: LoginRequest,
    conn: Annotated[asyncpg.Connection, Depends(db.acquire)],
):
    user = await authenticate_user(form_data.username, form_data.password, conn)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Login has failed",
        )
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username}, expire_delta=access_token_expires
    )
    response.set_cookie(**_cookie_generator(access_token))
    return {"message": "Logged in successfully"}


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    response: Response,
    user_data: RegisterRequest,
    conn: Annotated[asyncpg.Connection, Depends(db.acquire)],
):

    hashed_password = get_password_hash(user_data.password)

    # Insert the new user
    try:
        user = await conn.fetchrow(
            """
            INSERT INTO users
               (username,
                email,
                display_name,
                hashed_password,
                first_name,
                last_name) VALUES ($1, $2, $3, $4, $5, $6) RETURNING username
            """,
            user_data.username,
            user_data.email,
            user_data.display_name,
            hashed_password,
            user_data.first_name,
            user_data.last_name,
        )
    except asyncpg.UniqueViolationError as e:
        msg = e.as_dict().get("constraint_name")
        if msg == "users_username_key":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Username already taken",
            ) from e

        if msg == "users_email_key":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Email already registered",
            ) from e

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Resource already exists",
        ) from e
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    access_token = create_access_token(data={"sub": user["username"]})

    response.set_cookie(**_cookie_generator(access_token))
    return {"message": "Successfully registered"}


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie(**_cookie_generator())
    return {"message": "Logged out"}


@router.get("/me", response_model=User)
async def read_me(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    return current_user
