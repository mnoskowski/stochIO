import random
import re
from collections.abc import Callable, Mapping
from types import MappingProxyType

from molmass import Formula, FormulaError

from app.chem.problem import Problem

GeneratorFn = Callable[[int], Problem]

STOICH_COMPOUNDS: tuple[tuple[str, str], ...] = (
    ("H2O", "water"),
    ("NaCl", "sodium chloride"),
    ("CaCO3", "calcium carbonate"),
    ("H2SO4", "sulfuric acid"),
    ("NaOH", "sodium hydroxide"),
    ("Ca(OH)2", "calcium hydroxide"),
    ("Al2(SO4)3", "aluminum sulfate"),
    ("C6H12O6", "glucose"),
    ("NH3", "ammonia"),
    ("CO2", "carbon dioxide"),
    ("KMnO4", "potassium permanganate"),
    ("Na2CO3", "sodium carbonate"),
    ("CuSO4", "copper(II) sulfate"),
    ("Fe2O3", "iron(III) oxide"),
    ("AgNO3", "silver nitrate"),
    ("MgCl2", "magnesium chloride"),
    ("HCl", "hydrochloric acid"),
    ("HNO3", "nitric acid"),
    ("K2Cr2O7", "potassium dichromate"),
)


def molar_mass(formula: str) -> float:
    """Compute molar mass (g/mol) from a chemical formula via molmass."""
    if not formula:
        raise ValueError("Formula cannot be empty")
    try:
        return float(Formula(formula).mass)
    except FormulaError as exc:
        raise ValueError(f"Invalid chemical formula: {formula}") from exc


def format_formula_latex(formula: str) -> str:
    """Render a chemical formula as LaTeX, e.g. 'Al2(SO4)3'."""
    subscripted = re.sub(r"(\d+)", r"_{\1}", formula)
    return rf"\mathrm{{{subscripted}}}"


def mass_to_moles(seed: int) -> Problem:
    """Generate a deterministic mass-to-moles stoichiometry problem (n = m / M)."""
    rng = random.Random(seed)
    formula, name = rng.choice(STOICH_COMPOUNDS)
    mass_g = round(rng.uniform(5.0, 250.0), 1)

    m_molar = molar_mass(formula)
    moles = mass_g / m_molar
    formula_tex = format_formula_latex(formula)

    prompt_latex = (
        f"Calculate the amount of substance (in $\\mathrm{{mol}}$) in "
        f"${mass_g:.1f}\\,\\mathrm{{g}}$ of {name} (${formula_tex}$)."
    )
    solution_latex = (
        f"M({formula_tex}) = {m_molar:.3f}\\,\\mathrm{{g\\,mol^{{-1}}}},\\quad "
        f"n = \\frac{{m}}{{M}} = \\frac{{{mass_g:.1f}}}{{{m_molar:.3f}}} "
        f"\\approx {moles:.3g}\\,\\mathrm{{mol}}"
    )

    return Problem(
        generator_key="stoich.mass_to_moles",
        seed=seed,
        prompt_latex=prompt_latex,
        answer=moles,
        unit="mol",
        sig_figs=3,
        rel_tol=0.01,
        solution_latex=solution_latex,
    )


GENERATORS: Mapping[str, GeneratorFn] = MappingProxyType(
    {
        "stoich.mass_to_moles": mass_to_moles,
    }
)


def generate_problem(generator_key: str, seed: int) -> Problem:
    """Look up a generator by key and produce a deterministic Problem for the seed."""
    try:
        generator = GENERATORS[generator_key]
    except KeyError as exc:
        raise KeyError(f"Unknown generator key: {generator_key}") from exc
    return generator(seed)
