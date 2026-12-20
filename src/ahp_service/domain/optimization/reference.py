"""Эталонный точный решатель полным перебором (для тестов и фолбэка)."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import product

from ahp_service.domain.optimization.entities import (
    PortfolioConstraints,
    PortfolioSolution,
    ProgramOption,
    SelectedProgram,
)


class BruteForcePortfolioSolver:
    """Перебор всех подмножеств программ — точный оптимум для небольших задач.

    Используется как эталон при тестировании Pyomo-решателя и как резервный
    вариант, если Pyomo/решатель недоступны в окружении.
    """

    method = "brute_force"

    def solve(
        self,
        options: Sequence[ProgramOption],
        constraints: PortfolioConstraints,
    ) -> PortfolioSolution:
        items = list(options)
        if not items:
            return PortfolioSolution(
                status="infeasible", method=self.method, message="Нет доступных программ"
            )
        mandatory = set(constraints.mandatory_ids)
        unknown = mandatory - {item.id for item in items}
        if unknown:
            return PortfolioSolution(
                status="infeasible",
                method=self.method,
                message="Обязательные программы отсутствуют среди доступных: "
                + ", ".join(sorted(unknown)),
            )
        best: tuple[float, tuple[SelectedProgram, ...], int] | None = None
        for mask in product((0, 1), repeat=len(items)):
            chosen = [item for item, flag in zip(items, mask, strict=True) if flag]
            ids = {item.id for item in chosen}
            if not mandatory <= ids:
                continue
            if not constraints.min_programs <= len(chosen) <= constraints.max_programs:
                continue
            total_cost = sum(item.cost_rub for item in chosen)
            if total_cost > constraints.budget_rub:
                continue
            total_score = sum(item.score for item in chosen)
            if best is None or total_score > best[0]:
                best = (
                    total_score,
                    tuple(
                        SelectedProgram(
                            option_id=item.id,
                            name=item.name,
                            score=item.score,
                            cost_rub=item.cost_rub,
                        )
                        for item in sorted(chosen, key=lambda option: option.score, reverse=True)
                    ),
                    total_cost,
                )
        if best is None:
            return PortfolioSolution(
                status="infeasible",
                method=self.method,
                message="При заданных ограничениях допустимого портфеля не существует",
            )
        total_score, selected, total_cost = best
        return PortfolioSolution(
            status="optimal",
            method=self.method,
            selected=selected,
            total_score=total_score,
            total_cost_rub=total_cost,
        )
