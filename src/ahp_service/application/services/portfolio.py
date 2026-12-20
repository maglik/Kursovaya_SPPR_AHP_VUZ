"""Сценарий контекста Optimization: выбор портфеля программ по AHP-оценкам (Pyomo/MILO)."""

from __future__ import annotations

from ahp_service.application.ports import UnitOfWorkFactory
from ahp_service.application.services.tasks import NotFoundError, ValidationError
from ahp_service.domain.optimization import (
    BruteForcePortfolioSolver,
    PortfolioConstraints,
    PortfolioSolution,
    PortfolioSolved,
    PortfolioSolver,
    ProgramOption,
)


class PortfolioService:
    """Применяет MILO-модель (Pyomo) к результатам расчёта AHP.

    Берёт глобальные приоритеты альтернатив задачи (``g = Vw``) в качестве
    коэффициентов целевой функции, стоимость программ из справочника — в
    качестве коэффициентов бюджетного ограничения и решает задачу выбора
    портфеля программ: какие программы магистратуры выбрать при заданном
    бюджете, числе программ и обязательных альтернативах.
    """

    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        solver: PortfolioSolver | None = None,
        fallback: PortfolioSolver | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._fallback = fallback or BruteForcePortfolioSolver()
        if solver is None:
            from ahp_service.infrastructure.optimization import PyomoPortfolioSolver

            candidate = PyomoPortfolioSolver()
            solver = candidate if candidate.available() else self._fallback
        self._solver = solver

    @property
    def solver_method(self) -> str:
        return self._solver.method

    @property
    def pyomo_available(self) -> bool:
        return self._solver.method == "pyomo"

    def build_options(self, owner_id: str, task_id: str) -> tuple[list[ProgramOption], str]:
        """Построить список программ-кандидатов из задачи AHP и справочника."""
        with self._uow_factory() as uow:
            task = uow.tasks.get(task_id)
            if task is None or task.owner_id != owner_id:
                raise NotFoundError("Задача выбора не найдена")
            if task.result is None:
                raise ValidationError(
                    "Сначала рассчитайте рейтинг AHP — оценки альтернатив нужны для оптимизации"
                )
            programs = {
                str(program.id): program for program in uow.programs.list(include_archived=True)
            }
            scores = {item.alternative_id: item.score for item in task.result.scores}
            options: list[ProgramOption] = []
            for alt_id, alt_name in task.alternatives:
                program = programs.get(alt_id)
                options.append(
                    ProgramOption(
                        id=alt_id,
                        name=program.title if program else alt_name,
                        score=scores.get(alt_id, 0.0),
                        cost_rub=program.tuition_rub if program else 0,
                        city=program.city if program else "",
                        study_form=program.study_form if program else "",
                        dormitory=program.dormitory if program else False,
                    )
                )
            return options, task.title

    def solve(
        self,
        owner_id: str,
        task_id: str,
        *,
        budget_rub: int,
        min_programs: int = 1,
        max_programs: int = 3,
        mandatory_ids: list[str] | None = None,
    ) -> PortfolioSolution:
        options, title = self.build_options(owner_id, task_id)
        constraints = PortfolioConstraints(
            budget_rub=budget_rub,
            min_programs=min_programs,
            max_programs=max_programs,
            mandatory_ids=tuple(mandatory_ids or ()),
        )
        if constraints.max_programs > len(options):
            constraints = PortfolioConstraints(
                budget_rub=budget_rub,
                min_programs=min(min_programs, len(options)),
                max_programs=len(options),
                mandatory_ids=constraints.mandatory_ids,
            )
        solution = self._solve_with_fallback(options, constraints)
        with self._uow_factory() as uow:
            uow.collect(
                [
                    PortfolioSolved(
                        task_id=task_id,
                        method=solution.method,
                        status=solution.status,
                        selected_count=len(solution.selected),
                        total_score=solution.total_score,
                        total_cost_rub=solution.total_cost_rub,
                    )
                ]
            )
            uow.commit()
        del title
        return solution

    def _solve_with_fallback(
        self, options: list[ProgramOption], constraints: PortfolioConstraints
    ) -> PortfolioSolution:
        try:
            return self._solver.solve(options, constraints)
        except Exception:  # noqa: BLE001 - при сбое решателя используем точный перебор
            if self._solver.method == "brute_force":
                raise
            return self._fallback.solve(options, constraints)
