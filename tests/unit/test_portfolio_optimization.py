"""Юнит-тесты MILO-модели выбора портфеля программ (Pyomo + HiGHS) и эталона."""

from __future__ import annotations

import pytest

from ahp_service.domain.optimization import (
    BruteForcePortfolioSolver,
    PortfolioConstraintError,
    PortfolioConstraints,
    ProgramOption,
)
from ahp_service.infrastructure.optimization import PyomoPortfolioSolver

OPTIONS = [
    ProgramOption("1", "ЛЭТИ", score=0.30, cost_rub=290_000),
    ProgramOption("2", "ИТМО", score=0.25, cost_rub=450_000),
    ProgramOption("3", "СПбПУ", score=0.20, cost_rub=260_000),
    ProgramOption("4", "МГУ", score=0.15, cost_rub=390_000),
    ProgramOption("5", "ВШЭ", score=0.10, cost_rub=350_000),
]


def _pyomo_solver() -> PyomoPortfolioSolver:
    solver = PyomoPortfolioSolver()
    if not solver.available():
        pytest.skip("Pyomo/HiGHS недоступны в окружении")
    return solver


class TestEntities:
    def test_option_validation(self) -> None:
        with pytest.raises(PortfolioConstraintError):
            ProgramOption("1", "X", score=0.1, cost_rub=-1)
        with pytest.raises(PortfolioConstraintError):
            ProgramOption("1", "X", score=-0.1, cost_rub=1)

    def test_constraints_validation(self) -> None:
        with pytest.raises(PortfolioConstraintError):
            PortfolioConstraints(budget_rub=-1)
        with pytest.raises(PortfolioConstraintError):
            PortfolioConstraints(budget_rub=1, min_programs=-1)
        with pytest.raises(PortfolioConstraintError):
            PortfolioConstraints(budget_rub=1, min_programs=1, max_programs=0)
        with pytest.raises(PortfolioConstraintError):
            PortfolioConstraints(budget_rub=1, min_programs=3, max_programs=2)


class TestBruteForce:
    def test_optimal_selection(self) -> None:
        solver = BruteForcePortfolioSolver()
        solution = solver.solve(OPTIONS, PortfolioConstraints(budget_rub=600_000, max_programs=3))
        assert solution.is_optimal
        assert [item.option_id for item in solution.selected] == ["1", "3"]
        assert solution.total_cost_rub == 550_000
        assert solution.total_score == pytest.approx(0.50)

    def test_budget_too_small_is_infeasible(self) -> None:
        solution = BruteForcePortfolioSolver().solve(
            OPTIONS, PortfolioConstraints(budget_rub=100_000)
        )
        assert not solution.is_optimal
        assert solution.status == "infeasible"

    def test_empty_options_infeasible(self) -> None:
        solution = BruteForcePortfolioSolver().solve([], PortfolioConstraints(budget_rub=1))
        assert not solution.is_optimal

    def test_unknown_mandatory_infeasible(self) -> None:
        solution = BruteForcePortfolioSolver().solve(
            OPTIONS, PortfolioConstraints(budget_rub=1_000_000, mandatory_ids=("999",))
        )
        assert not solution.is_optimal
        assert "999" in solution.message

    def test_mandatory_and_bounds(self) -> None:
        solution = BruteForcePortfolioSolver().solve(
            OPTIONS,
            PortfolioConstraints(
                budget_rub=1_000_000, min_programs=2, max_programs=2, mandatory_ids=("2",)
            ),
        )
        assert solution.is_optimal
        chosen = {item.option_id for item in solution.selected}
        assert chosen == {"1", "2"}
        assert len(solution.selected) == 2


class TestPyomoSolver:
    def test_matches_brute_force_optimum(self) -> None:
        pyomo_solver = _pyomo_solver()
        brute = BruteForcePortfolioSolver()
        constraints = PortfolioConstraints(budget_rub=600_000, max_programs=3)
        pyomo_solution = pyomo_solver.solve(OPTIONS, constraints)
        reference = brute.solve(OPTIONS, constraints)
        assert pyomo_solution.is_optimal
        assert pyomo_solution.method == "pyomo"
        assert {item.option_id for item in pyomo_solution.selected} == {
            item.option_id for item in reference.selected
        }
        assert pyomo_solution.total_score == pytest.approx(reference.total_score, abs=1e-6)
        assert pyomo_solution.total_cost_rub == reference.total_cost_rub

    def test_mandatory_constraint(self) -> None:
        pyomo_solver = _pyomo_solver()
        solution = pyomo_solver.solve(
            OPTIONS,
            PortfolioConstraints(budget_rub=1_500_000, max_programs=3, mandatory_ids=("2", "4")),
        )
        assert solution.is_optimal
        chosen = {item.option_id for item in solution.selected}
        assert {"2", "4"} <= chosen
        assert "1" in chosen
        assert len(chosen) == 3

    def test_min_count_infeasible_under_budget(self) -> None:
        pyomo_solver = _pyomo_solver()
        solution = pyomo_solver.solve(
            OPTIONS, PortfolioConstraints(budget_rub=100_000, min_programs=2, max_programs=3)
        )
        assert not solution.is_optimal
        assert solution.status == "infeasible"

    def test_exact_count(self) -> None:
        pyomo_solver = _pyomo_solver()
        solution = pyomo_solver.solve(
            OPTIONS, PortfolioConstraints(budget_rub=1_000_000, min_programs=2, max_programs=2)
        )
        assert solution.is_optimal
        assert len(solution.selected) == 2
        # Лучшая пара по сумме оценок: ЛЭТИ (0.30) + ИТМО (0.25), стоимость 740 000 <= 1 000 000.
        assert [item.option_id for item in solution.selected] == ["1", "2"]

    def test_unknown_mandatory_infeasible(self) -> None:
        solution = _pyomo_solver().solve(
            OPTIONS, PortfolioConstraints(budget_rub=1_000_000, mandatory_ids=("999",))
        )
        assert not solution.is_optimal
        assert "999" in solution.message

    def test_empty_options_infeasible(self) -> None:
        solution = _pyomo_solver().solve([], PortfolioConstraints(budget_rub=1))
        assert not solution.is_optimal

    def test_solver_metadata(self) -> None:
        assert _pyomo_solver().method == "pyomo"
        assert _pyomo_solver().available() is True
