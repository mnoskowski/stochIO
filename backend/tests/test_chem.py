import math
import re

import pytest

from app.chem.generators import (
    GENERATORS,
    SOLUBLE_SOLUTES,
    STOICH_COMPOUNDS,
    format_formula_latex,
    generate_problem,
    mass_to_moles,
    molar_mass,
    moles_to_mass,
    solution_molarity_basic,
)
from app.chem.problem import Problem, check_answer


@pytest.mark.parametrize(
    "formula, expected_mass",
    [
        ("H2O", 18.015),
        ("NaCl", 58.443),
        ("Ca(OH)2", 74.093),
        ("H2SO4", 98.079),
        ("CaCO3", 100.087),
        ("C6H12O6", 180.156),
        ("Al2(SO4)3", 342.150),
    ],
)
def test_molar_mass_matches_reference_values(
    formula: str, expected_mass: float
) -> None:
    assert math.isclose(molar_mass(formula), expected_mass, abs_tol=1e-2)


@pytest.mark.parametrize("invalid_formula", ["", "Ca(OH", "Xx2O", "H2O!"])
def test_molar_mass_rejects_invalid_formulas(invalid_formula: str) -> None:
    with pytest.raises(ValueError):
        molar_mass(invalid_formula)


def test_format_formula_latex() -> None:
    assert format_formula_latex("Al2(SO4)3") == r"\mathrm{Al_{2}(SO_{4})_{3}}"
    assert format_formula_latex("NaCl") == r"\mathrm{NaCl}"


def test_all_compounds_have_valid_molar_mass() -> None:
    for formula, name in (*STOICH_COMPOUNDS, *SOLUBLE_SOLUTES):
        assert name
        assert molar_mass(formula) > 0


def test_check_answer_tolerance_boundaries() -> None:
    problem = Problem(
        generator_key="test",
        seed=1,
        prompt_latex="",
        answer=10.0,
        unit="mol",
        rel_tol=0.01,
    )
    assert check_answer(10.0, problem) is True
    assert check_answer(10.099, problem) is True
    assert check_answer(9.901, problem) is True
    assert check_answer(10.101, problem) is False
    assert check_answer(9.899, problem) is False


@pytest.mark.parametrize("bad_value", [math.nan, math.inf, -math.inf])
def test_check_answer_rejects_non_finite_values(bad_value: float) -> None:
    problem = Problem(
        generator_key="test",
        seed=1,
        prompt_latex="",
        answer=1.0,
        unit="mol",
    )
    assert check_answer(bad_value, problem) is False


def test_check_answer_handles_zero_target() -> None:
    problem = Problem(
        generator_key="test",
        seed=1,
        prompt_latex="",
        answer=0.0,
        unit="mol",
        abs_tol=1e-6,
    )
    assert check_answer(0.0, problem) is True
    assert check_answer(5e-7, problem) is True
    assert check_answer(2e-6, problem) is False


@pytest.mark.parametrize("generator_key", list(GENERATORS.keys()))
def test_all_generators_are_deterministic(generator_key: str) -> None:
    p1 = generate_problem(generator_key, seed=42)
    p2 = generate_problem(generator_key, seed=42)
    p3 = generate_problem(generator_key, seed=43)

    assert p1 == p2
    assert p1 != p3


def test_mass_to_moles_independent_recomputation() -> None:
    problem = mass_to_moles(seed=12345)
    mass_match = re.search(r"\$(\d+\.\d)\\,\\mathrm\{g\}\$", problem.prompt_latex)
    assert mass_match is not None
    mass_g = float(mass_match.group(1))

    matched_formulas = [
        formula
        for formula, _ in STOICH_COMPOUNDS
        if format_formula_latex(formula) in problem.prompt_latex
    ]
    assert len(matched_formulas) == 1
    expected_moles = mass_g / molar_mass(matched_formulas[0])

    assert math.isclose(problem.answer, expected_moles, rel_tol=1e-12)


def test_moles_to_mass_independent_recomputation() -> None:
    problem = moles_to_mass(seed=12345)
    moles_match = re.search(r"\$(\d+\.\d{3})\\,\\mathrm\{mol\}\$", problem.prompt_latex)
    assert moles_match is not None
    moles = float(moles_match.group(1))

    matched_formulas = [
        formula
        for formula, _ in STOICH_COMPOUNDS
        if format_formula_latex(formula) in problem.prompt_latex
    ]
    assert len(matched_formulas) == 1
    expected_mass = moles * molar_mass(matched_formulas[0])

    assert math.isclose(problem.answer, expected_mass, rel_tol=1e-12)


def test_solution_molarity_independent_recomputation() -> None:
    problem = solution_molarity_basic(seed=12345)
    mass_match = re.search(r"\$(\d+\.\d)\\,\\mathrm\{g\}\$", problem.prompt_latex)
    vol_match = re.search(r"\$(\d+\.\d)\\,\\mathrm\{mL\}\$", problem.prompt_latex)
    assert mass_match is not None
    assert vol_match is not None

    mass_g = float(mass_match.group(1))
    volume_l = float(vol_match.group(1)) / 1000.0

    matched_formulas = [
        formula
        for formula, _ in SOLUBLE_SOLUTES
        if format_formula_latex(formula) in problem.prompt_latex
    ]
    assert len(matched_formulas) == 1
    expected_molarity = (mass_g / molar_mass(matched_formulas[0])) / volume_l

    assert math.isclose(problem.answer, expected_molarity, rel_tol=1e-12)


@pytest.mark.parametrize(
    "generator_key, expected_unit, min_ans, max_ans",
    [
        ("stoich.mass_to_moles", "mol", 0.01, 20.0),
        ("stoich.moles_to_mass", "g", 0.5, 4000.0),
        ("solution.molarity_basic", "mol/L", 0.001, 2.0),
    ],
)
def test_generators_fuzz_1000_seeds(
    generator_key: str, expected_unit: str, min_ans: float, max_ans: float
) -> None:
    for seed in range(1000):
        problem = generate_problem(generator_key, seed)
        assert problem.generator_key == generator_key
        assert problem.seed == seed
        assert problem.unit == expected_unit
        assert math.isfinite(problem.answer)
        assert min_ans < problem.answer < max_ans
        assert problem.prompt_latex
        assert problem.solution_latex
        assert check_answer(problem.answer, problem) is True


def test_generate_problem_unknown_key() -> None:
    assert set(GENERATORS.keys()) == {
        "stoich.mass_to_moles",
        "stoich.moles_to_mass",
        "solution.molarity_basic",
    }
    with pytest.raises(KeyError):
        generate_problem("nonexistent.generator", seed=1)
