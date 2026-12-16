import secrets
import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import case, func, select

from app.api.auth import get_current_user, get_optional_user
from app.chem.generators import GENERATORS, generate_problem
from app.chem.problem import check_answer
from app.core.db import SessionDep
from app.core.tokens import (
    InvalidProblemTokenError,
    sign_problem_token,
    verify_problem_token,
)
from app.models import ProblemAttempt
from app.schemas.problems import (
    GeneratorStats,
    ModesResponse,
    ProblemCheckRequest,
    ProblemCheckResponse,
    ProblemIssueResponse,
    UserStatsResponse,
)
from app.schemas.user import User

router = APIRouter(prefix="/problems", tags=["problems"])

_MAX_SEED = (1 << 63) - 1


@router.get("/modes", response_model=ModesResponse)
async def list_modes() -> ModesResponse:
    return ModesResponse(modes=sorted(GENERATORS.keys()))


@router.get("/stats", response_model=UserStatsResponse)
async def get_user_stats(
    current_user: Annotated[User, Depends(get_current_user)],
    session: SessionDep,
) -> UserStatsResponse:
    stmt = (
        select(
            ProblemAttempt.generator_key,
            func.count(ProblemAttempt.id).label("attempts"),
            func.coalesce(
                func.sum(case((ProblemAttempt.is_correct, 1), else_=0)), 0
            ).label("correct"),
            func.coalesce(func.avg(ProblemAttempt.duration_ms), 0).label(
                "avg_duration_ms"
            ),
        )
        .where(ProblemAttempt.user_id == current_user.id)
        .group_by(ProblemAttempt.generator_key)
        .order_by(ProblemAttempt.generator_key)
    )
    rows = (await session.execute(stmt)).all()

    by_generator: list[GeneratorStats] = []
    total_attempts = 0
    total_correct = 0
    for generator_key, attempts, correct, avg_duration_ms in rows:
        attempts_int = int(attempts)
        correct_int = int(correct)
        total_attempts += attempts_int
        total_correct += correct_int
        by_generator.append(
            GeneratorStats(
                generator_key=generator_key,
                attempts=attempts_int,
                correct=correct_int,
                accuracy=round(correct_int / attempts_int, 4) if attempts_int else 0.0,
                avg_duration_ms=int(round(float(avg_duration_ms))),
            )
        )

    return UserStatsResponse(
        total_attempts=total_attempts,
        total_correct=total_correct,
        by_generator=by_generator,
    )


@router.get("/{generator_key}", response_model=ProblemIssueResponse)
async def issue_problem(generator_key: str) -> ProblemIssueResponse:
    if generator_key not in GENERATORS:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown generator mode: {generator_key}",
        )

    seed = secrets.randbelow(_MAX_SEED) + 1
    problem = generate_problem(generator_key, seed)
    token = sign_problem_token(generator_key, seed)

    return ProblemIssueResponse(
        generator_key=problem.generator_key,
        prompt_latex=problem.prompt_latex,
        unit=problem.unit,
        sig_figs=problem.sig_figs,
        token=token,
    )


@router.post("/check", response_model=ProblemCheckResponse)
async def check_problem_answer(
    body: ProblemCheckRequest,
    session: SessionDep,
    current_user: Annotated[User | None, Depends(get_optional_user)],
) -> ProblemCheckResponse:
    now_ms = int(time.time() * 1000)
    try:
        payload = verify_problem_token(body.token, now_ms=now_ms)
    except InvalidProblemTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    try:
        problem = generate_problem(payload.generator_key, payload.seed)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unknown generator in token",
        ) from exc

    is_correct = check_answer(body.answer, problem)
    duration_ms = max(0, now_ms - payload.issued_at_ms)

    recorded = False
    if current_user is not None:
        session.add(
            ProblemAttempt(
                user_id=current_user.id,
                generator_key=problem.generator_key,
                seed=problem.seed,
                user_answer=body.answer,
                correct_answer=problem.answer,
                is_correct=is_correct,
                duration_ms=duration_ms,
            )
        )
        await session.commit()
        recorded = True

    return ProblemCheckResponse(
        is_correct=is_correct,
        correct_answer=problem.answer,
        unit=problem.unit,
        solution_latex=problem.solution_latex,
        duration_ms=duration_ms,
        recorded=recorded,
    )
