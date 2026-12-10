import os
from collections.abc import AsyncIterator
from urllib.parse import urlparse

import pytest
from httpx2 import ASGITransport, AsyncClient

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

from app.main import app, db  # noqa: E402


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            async with db.pool.acquire() as conn:
                await conn.execute("TRUNCATE users RESTART IDENTITY CASCADE")
            yield client
