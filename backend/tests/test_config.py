import pytest

from app.core.config import normalize_async_database_url


@pytest.mark.parametrize(
    "raw_url, expected",
    [
        (
            "postgresql://dev:dev@localhost:5433/stochio",
            "postgresql+asyncpg://dev:dev@localhost:5433/stochio",
        ),
        (
            "postgres://u:p@host/db",
            "postgresql+asyncpg://u:p@host/db",
        ),
        (
            "postgresql://u:p@ep-cool.eu-central-1.aws.neon.tech/neondb"
            "?sslmode=require&channel_binding=require",
            "postgresql+asyncpg://u:p@ep-cool.eu-central-1.aws.neon.tech/neondb"
            "?ssl=require",
        ),
        (
            "postgresql+asyncpg://u:p@host/db?ssl=require",
            "postgresql+asyncpg://u:p@host/db?ssl=require",
        ),
    ],
)
def test_normalize_async_database_url(raw_url: str, expected: str) -> None:
    assert normalize_async_database_url(raw_url) == expected
