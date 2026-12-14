import os
from collections.abc import AsyncIterator
from urllib.parse import urlparse

import pytest
from httpx2 import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://dev:dev@localhost:5433/stochio_test"
)

os.environ.setdefault(
    "SECRET_KEY",
    "10zfl2c6p5nniqbc0sttmjpowot694ei",  # 32 characters
)

os.environ.setdefault("AUTH_COOKIE_SECURE", "false")

suffix = urlparse(TEST_DATABASE_URL).path.lstrip("/")
if not suffix.endswith("_test"):
    raise RuntimeError("Database URL should end with '_test'")

os.environ["DATABASE_URL"] = TEST_DATABASE_URL

# Settings() reads env at import (app imports it) thus app must be imported after
from app.core.db import engine, get_session  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    async with engine.connect() as conn:
        transaction = await conn.begin()
        session = AsyncSession(
            bind=conn,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        try:
            yield session
        finally:
            await session.close()
            await transaction.rollback()
    await engine.dispose()


@pytest.fixture
async def client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    async def override_get_session() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_session] = override_get_session
    try:
        async with app.router.lifespan_context(app):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as ac:
                yield ac
    finally:
        app.dependency_overrides.clear()
