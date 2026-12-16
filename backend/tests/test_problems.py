import math
import uuid

import pytest
from fastapi import status
from httpx2 import AsyncClient

from app.chem.generators import GENERATORS, generate_problem
from app.core.tokens import (
    InvalidProblemTokenError,
    sign_problem_token,
    verify_problem_token,
)


def test_problem_token_round_trip() -> None:
    token = sign_problem_token("stoich.mass_to_moles", seed=98765, now_ms=1_000_000)
    payload = verify_problem_token(token, now_ms=1_005_000)

    assert payload.generator_key == "stoich.mass_to_moles"
    assert payload.seed == 98765
    assert payload.issued_at_ms == 1_000_000


def test_problem_token_rejects_tampering() -> None:
    token = sign_problem_token("stoich.mass_to_moles", seed=42, now_ms=1_000_000)
    payload_b64, sig_b64 = token.split(".")
    flipped_sig = ("A" if sig_b64[0] != "A" else "B") + sig_b64[1:]

    with pytest.raises(InvalidProblemTokenError):
        verify_problem_token(f"{payload_b64}.{flipped_sig}", now_ms=1_000_001)

    with pytest.raises(InvalidProblemTokenError):
        verify_problem_token("not-even-two-parts", now_ms=1_000_001)


def test_problem_token_rejects_expired_or_future() -> None:
    token = sign_problem_token("stoich.mass_to_moles", seed=42, now_ms=1_000_000)

    with pytest.raises(InvalidProblemTokenError):
        verify_problem_token(token, now_ms=1_000_000 + 3601 * 1000, ttl_seconds=3600)

    with pytest.raises(InvalidProblemTokenError):
        verify_problem_token(token, now_ms=999_000)


async def test_list_modes(client: AsyncClient) -> None:
    response = await client.get("/problems/modes")
    assert response.status_code == status.HTTP_200_OK, response.text
    assert response.json()["modes"] == sorted(GENERATORS.keys())


@pytest.mark.parametrize("generator_key", sorted(GENERATORS.keys()))
async def test_issue_problem_hides_answer(
    client: AsyncClient, generator_key: str
) -> None:
    response = await client.get(f"/problems/{generator_key}")
    assert response.status_code == status.HTTP_200_OK, response.text

    body = response.json()
    assert body["generator_key"] == generator_key
    assert body["prompt_latex"]
    assert body["unit"]
    assert body["sig_figs"] == 3
    assert body["token"]
    assert "answer" not in body
    assert "solution_latex" not in body


async def test_issue_problem_unknown_mode_returns_404(client: AsyncClient) -> None:
    response = await client.get("/problems/does.not.exist")
    assert response.status_code == status.HTTP_404_NOT_FOUND, response.text


async def test_guest_check_correct_and_wrong_answers(client: AsyncClient) -> None:
    issue = await client.get("/problems/stoich.mass_to_moles")
    assert issue.status_code == status.HTTP_200_OK, issue.text
    token = issue.json()["token"]

    payload = verify_problem_token(token)
    expected = generate_problem(payload.generator_key, payload.seed)

    ok_resp = await client.post(
        "/problems/check",
        json={"token": token, "answer": expected.answer},
    )
    assert ok_resp.status_code == status.HTTP_200_OK, ok_resp.text
    ok_body = ok_resp.json()
    assert ok_body["is_correct"] is True
    assert ok_body["recorded"] is False
    assert ok_body["unit"] == expected.unit
    assert ok_body["solution_latex"] == expected.solution_latex
    assert ok_body["duration_ms"] >= 0
    assert math.isclose(ok_body["correct_answer"], expected.answer, rel_tol=1e-12)

    wrong_resp = await client.post(
        "/problems/check",
        json={"token": token, "answer": expected.answer * 2.0},
    )
    assert wrong_resp.status_code == status.HTTP_200_OK, wrong_resp.text
    assert wrong_resp.json()["is_correct"] is False
    assert wrong_resp.json()["recorded"] is False


async def test_check_rejects_bad_and_expired_tokens(client: AsyncClient) -> None:
    bad_resp = await client.post(
        "/problems/check",
        json={"token": "tampered.token", "answer": 1.0},
    )
    assert bad_resp.status_code == status.HTTP_400_BAD_REQUEST, bad_resp.text

    expired_token = sign_problem_token("stoich.mass_to_moles", seed=1, now_ms=1_000)
    expired_resp = await client.post(
        "/problems/check",
        json={"token": expired_token, "answer": 1.0},
    )
    assert expired_resp.status_code == status.HTTP_400_BAD_REQUEST, expired_resp.text


async def test_stats_requires_authentication(client: AsyncClient) -> None:
    response = await client.get("/problems/stats")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED, response.text


async def test_authenticated_attempts_persist_and_aggregate_stats(
    client: AsyncClient,
) -> None:
    suffix = uuid.uuid4().hex[:8]
    reg = await client.post(
        "/auth/register",
        json={
            "username": f"chem_{suffix}",
            "email": f"chem_{suffix}@example.com",
            "password": "StrongPass123!",
            "display_name": "Chemist",
        },
    )
    assert reg.status_code == status.HTTP_201_CREATED, reg.text

    empty_stats = await client.get("/problems/stats")
    assert empty_stats.status_code == status.HTTP_200_OK, empty_stats.text
    assert empty_stats.json() == {
        "total_attempts": 0,
        "total_correct": 0,
        "by_generator": [],
    }

    submissions = [
        ("stoich.mass_to_moles", True),
        ("stoich.mass_to_moles", False),
        ("solution.molarity_basic", True),
    ]
    for mode, should_pass in submissions:
        issue = await client.get(f"/problems/{mode}")
        assert issue.status_code == status.HTTP_200_OK, issue.text
        token = issue.json()["token"]
        payload = verify_problem_token(token)
        problem = generate_problem(payload.generator_key, payload.seed)

        submitted_answer = problem.answer if should_pass else problem.answer * 5.0
        check = await client.post(
            "/problems/check",
            json={"token": token, "answer": submitted_answer},
        )
        assert check.status_code == status.HTTP_200_OK, check.text
        assert check.json()["is_correct"] is should_pass
        assert check.json()["recorded"] is True

    stats_resp = await client.get("/problems/stats")
    assert stats_resp.status_code == status.HTTP_200_OK, stats_resp.text
    stats = stats_resp.json()

    assert stats["total_attempts"] == 3
    assert stats["total_correct"] == 2
    by_mode = {row["generator_key"]: row for row in stats["by_generator"]}
    assert by_mode["stoich.mass_to_moles"]["attempts"] == 2
    assert by_mode["stoich.mass_to_moles"]["correct"] == 1
    assert by_mode["stoich.mass_to_moles"]["accuracy"] == 0.5
    assert by_mode["stoich.mass_to_moles"]["avg_duration_ms"] >= 0

    assert by_mode["solution.molarity_basic"]["attempts"] == 1
    assert by_mode["solution.molarity_basic"]["correct"] == 1
    assert by_mode["solution.molarity_basic"]["accuracy"] == 1.0
