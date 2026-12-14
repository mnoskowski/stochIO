import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Problem:
    generator_key: str
    seed: int
    prompt_latex: str
    answer: float
    unit: str
    sig_figs: int = 3
    rel_tol: float = 0.01
    abs_tol: float = 1e-9
    solution_latex: str = ""


def check_answer(user_answer: float, problem: Problem) -> bool:
    """Return True if user_answer is within rel_tol of problem.answer (or abs_tol)."""
    if not math.isfinite(user_answer):
        return False
    tolerance = max(problem.rel_tol * abs(problem.answer), problem.abs_tol)
    return abs(user_answer - problem.answer) <= tolerance
