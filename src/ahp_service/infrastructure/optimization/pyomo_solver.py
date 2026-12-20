"""Pyomo-решатель задачи выбора портфеля программ (MILO, решатель HiGHS).

Модель — задача смешанно-целочисленного линейного программирования:

    max  Σ_i score_i · x_i
    при  Σ_i cost_i · x_i ≤ budget
         min_programs ≤ Σ_i x_i ≤ max_programs
         x_i = 1 для обязательных программ
         x_i ∈ {0, 1}

Построена по образцу учебных моделей курса: ``pyo.ConcreteModel``,
``pyo.Var(domain=pyo.Binary)``, ``@m.Objective(sense=pyo.maximize)``,
``pyo.Constraint`` и ``pyo.SolverFactory("appsi_highs")``.
"""

from __future__ import annotations

from collections.abc import Sequence

from ahp_service.domain.optimization.entities import (
    PortfolioConstraints,
    PortfolioSolution,
    ProgramOption,
    SelectedProgram,
)


class PyomoPortfolioSolver:
    """MILO-решатель портфеля программ на Pyomo + HiGHS."""

    method = "pyomo"

    def __init__(self, solver_name: str = "appsi_highs") -> None:
        self._solver_name = solver_name

    def available(self) -> bool:
        try:
            import pyomo.environ as pyo
        except ImportError:
            return False
        return bool(pyo.SolverFactory(self._solver_name).available())

    def solve(
        self,
        options: Sequence[ProgramOption],
        constraints: PortfolioConstraints,
    ) -> PortfolioSolution:
        import pyomo.environ as pyo

        items = list(options)
        if not items:
            return PortfolioSolution(
                status="infeasible", method=self.method, message="Нет доступных программ"
            )
        available_ids = {item.id for item in items}
        unknown = set(constraints.mandatory_ids) - available_ids
        if unknown:
            return PortfolioSolution(
                status="infeasible",
                method=self.method,
                message="Обязательные программы отсутствуют среди доступных: "
                + ", ".join(sorted(unknown)),
            )

        model = pyo.ConcreteModel("AHP portfolio selection")
        model.PROGRAMS = pyo.Set(initialize=[item.id for item in items])
        model.x = pyo.Var(model.PROGRAMS, domain=pyo.Binary)
        score = {item.id: item.score for item in items}
        cost = {item.id: item.cost_rub for item in items}

        @model.Objective(sense=pyo.maximize)
        def total_score(m) -> object:
            return sum(score[i] * m.x[i] for i in m.PROGRAMS)

        @model.Constraint()
        def budget(m) -> object:
            return sum(cost[i] * m.x[i] for i in m.PROGRAMS) <= constraints.budget_rub

        @model.Constraint()
        def min_count(m) -> object:
            return sum(m.x[i] for i in m.PROGRAMS) >= constraints.min_programs

        @model.Constraint()
        def max_count(m) -> object:
            return sum(m.x[i] for i in m.PROGRAMS) <= constraints.max_programs

        if constraints.mandatory_ids:
            model.MANDATORY = pyo.Set(initialize=list(constraints.mandatory_ids))
            model.mandatory = pyo.Constraint(model.MANDATORY, rule=lambda m, i: m.x[i] == 1)

        solver = pyo.SolverFactory(self._solver_name)
        if not solver.available():
            raise RuntimeError(f"Решатель {self._solver_name!r} недоступен")
        try:
            results = solver.solve(model)
        except RuntimeError as exc:
            # appsi_highs при недопустимой задаче не возвращает результаты, а
            # бросает RuntimeError «A feasible solution was not found».
            if "feasible solution" in str(exc).lower():
                return PortfolioSolution(
                    status="infeasible",
                    method=self.method,
                    message="При заданных ограничениях допустимого портфеля не существует",
                )
            raise
        status = self._termination_status(results)
        if status != "optimal":
            return PortfolioSolution(
                status="infeasible",
                method=self.method,
                message="При заданных ограничениях допустимого портфеля не существует",
            )

        chosen = [item for item in items if pyo.value(model.x[item.id]) >= 0.5]
        chosen.sort(key=lambda item: item.score, reverse=True)
        selected = tuple(
            SelectedProgram(
                option_id=item.id,
                name=item.name,
                score=item.score,
                cost_rub=item.cost_rub,
            )
            for item in chosen
        )
        return PortfolioSolution(
            status="optimal",
            method=self.method,
            selected=selected,
            total_score=sum(item.score for item in chosen),
            total_cost_rub=sum(item.cost_rub for item in chosen),
        )

    @staticmethod
    def _termination_status(results: object) -> str:
        """Привести статус Pyomo (SolverStatus/TerminationCondition) к строке."""
        termination = getattr(results, "termination_condition", None)
        if termination is None:
            solver_status = getattr(results, "solver", None)
            termination = getattr(solver_status, "termination_condition", None)
        status = getattr(getattr(results, "solver", None), "status", None)
        name = getattr(termination, "name", str(termination or "")).lower()
        status_name = getattr(status, "name", str(status or "")).lower()
        if "optimal" in name:
            return "optimal"
        if "infeasible" in name or "infeasible" in status_name:
            return "infeasible"
        return name or status_name or "unknown"
