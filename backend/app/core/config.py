from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


def normalize_async_database_url(url: str) -> str:
    """Convert standard libpq/Neon PostgreSQL URLs to SQLAlchemy+asyncpg format."""
    parsed = urlsplit(url)
    scheme = (
        "postgresql+asyncpg"
        if parsed.scheme in ("postgresql", "postgres")
        else parsed.scheme
    )

    raw_params = parse_qsl(parsed.query, keep_blank_values=True)
    has_ssl = any(k == "ssl" for k, _ in raw_params)
    cleaned_params: list[tuple[str, str]] = []
    for key, value in raw_params:
        if key == "channel_binding":
            continue
        if key == "sslmode":
            if not has_ssl:
                cleaned_params.append(("ssl", value))
            continue
        cleaned_params.append((key, value))

    return urlunsplit(
        (scheme, parsed.netloc, parsed.path, urlencode(cleaned_params), parsed.fragment)
    )


class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str = Field(min_length=32)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
    ]
    AUTH_COOKIE_SECURE: bool = True

    model_config = SettingsConfigDict(env_file=ENV_FILE)

    @property
    def async_database_url(self) -> str:
        return normalize_async_database_url(self.DATABASE_URL)


settings = Settings()  # type: ignore[call-arg]
