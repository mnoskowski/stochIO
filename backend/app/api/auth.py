from datetime import timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.db import SessionDep
from app.core.security import (
    create_access_token,
    decode_token,
    get_password_hash,
    verify_password,
)
from app.models import User as UserModel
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
    username: str, password: str, session: AsyncSession
) -> User | None:
    user = await session.scalar(select(UserModel).where(UserModel.username == username))
    if user is None:
        return None
    if user.disabled:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return User.model_validate(user)


async def get_current_user(
    session: SessionDep,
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
    user = await session.scalar(select(UserModel).where(UserModel.username == username))
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    if user.disabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled"
        )
    return User.model_validate(user)


async def get_optional_user(
    session: SessionDep,
    access_token: Annotated[str | None, Cookie()] = None,
) -> User | None:
    if not access_token:
        return None
    username = decode_token(access_token)
    if username is None:
        return None
    user = await session.scalar(select(UserModel).where(UserModel.username == username))
    if user is None or user.disabled:
        return None
    return User.model_validate(user)


@router.post("/login", status_code=status.HTTP_200_OK)
async def login_for_token(
    response: Response,
    form_data: LoginRequest,
    session: SessionDep,
):
    user = await authenticate_user(form_data.username, form_data.password, session)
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
    session: SessionDep,
):
    new_user = UserModel(
        username=user_data.username,
        email=user_data.email,
        display_name=user_data.display_name,
        hashed_password=get_password_hash(user_data.password),
        first_name=user_data.first_name,
        last_name=user_data.last_name,
    )
    session.add(new_user)

    try:
        await session.commit()
    except IntegrityError as e:
        await session.rollback()
        orig_cause = getattr(e.orig, "__cause__", None)
        constraint = getattr(orig_cause, "constraint_name", None)
        if constraint == "users_username_key":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Username already taken",
            ) from e
        if constraint == "users_email_key":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Email already registered",
            ) from e
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Resource already exists",
        ) from e

    access_token = create_access_token(data={"sub": new_user.username})

    response.set_cookie(**_cookie_generator(access_token))
    return {"message": "Successfully registered"}


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie(**_cookie_generator())
    return {"message": "Logged out"}


@router.get("/me", response_model=User)
async def read_me(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    return current_user
