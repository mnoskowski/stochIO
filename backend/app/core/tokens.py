import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass

from app.core.config import settings

PROBLEM_TOKEN_TTL_SECONDS = 3600


class InvalidProblemTokenError(ValueError):
    """Raised when a problem token is malformed, tampered with, or expired."""


@dataclass(frozen=True, slots=True)
class ProblemTokenPayload:
    generator_key: str
    seed: int
    issued_at_ms: int


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def _sign(payload_b64: str) -> str:
    digest = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return _b64url_encode(digest)


def sign_problem_token(
    generator_key: str,
    seed: int,
    *,
    now_ms: int | None = None,
) -> str:
    """Sign a generator key, seed, and issue timestamp with HMAC-SHA256."""
    issued_at_ms = int(time.time() * 1000) if now_ms is None else now_ms
    raw = json.dumps(
        {"g": generator_key, "s": seed, "t": issued_at_ms},
        separators=(",", ":"),
    ).encode("utf-8")
    payload_b64 = _b64url_encode(raw)
    sig_b64 = _sign(payload_b64)
    return f"{payload_b64}.{sig_b64}"


def verify_problem_token(
    token: str,
    *,
    now_ms: int | None = None,
    ttl_seconds: int = PROBLEM_TOKEN_TTL_SECONDS,
) -> ProblemTokenPayload:
    """Verify an HMAC-signed problem token and return its decoded payload."""
    parts = token.split(".")
    if len(parts) != 2:
        raise InvalidProblemTokenError("Malformed problem token")

    payload_b64, sig_b64 = parts
    expected_sig = _sign(payload_b64)
    if not hmac.compare_digest(sig_b64, expected_sig):
        raise InvalidProblemTokenError("Invalid problem token signature")

    try:
        data: object = json.loads(_b64url_decode(payload_b64))
    except (ValueError, UnicodeDecodeError) as exc:
        raise InvalidProblemTokenError("Corrupted problem token payload") from exc

    if not isinstance(data, dict):
        raise InvalidProblemTokenError("Invalid problem token structure")

    generator_key = data.get("g")  # type: ignore[reportUnknownMemberType]
    seed = data.get("s")  # type: ignore[reportUnknownMemberType]
    issued_at_ms = data.get("t")  # type: ignore[reportUnknownMemberType]

    if (
        not isinstance(generator_key, str)
        or not isinstance(seed, int)
        or isinstance(seed, bool)
        or not isinstance(issued_at_ms, int)
        or isinstance(issued_at_ms, bool)
    ):
        raise InvalidProblemTokenError("Invalid problem token fields")

    current_ms = int(time.time() * 1000) if now_ms is None else now_ms
    age_ms = current_ms - issued_at_ms
    if age_ms < 0 or age_ms > ttl_seconds * 1000:
        raise InvalidProblemTokenError("Problem token expired")

    return ProblemTokenPayload(
        generator_key=generator_key,
        seed=seed,
        issued_at_ms=issued_at_ms,
    )
