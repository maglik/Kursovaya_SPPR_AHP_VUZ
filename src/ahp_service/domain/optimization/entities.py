"""Сущности и объекты-значения контекста Optimization."""

from __future__ import annotations

from dataclasses import dataclass

from ahp_service.domain.shared.errors import DomainError


class PortfolioConstraintError(DomainError):
    """Некорректные ограничения задачи выбора портфеля."""


@dataclass(frozen=True)
class ProgramOption:
    """Кандидат на включение в портфель: программа с AHP-оценкой и стоимостью."""

    id: str
    name: str
    score: float
    cost_rub: int
    city: str = ""
    study_form: str = ""
    dormitory: bool = False

    def __post_init__(self) -> None:
        if self.cost_rub < 0:
            raise PortfolioConstraintError("Стоимость программы не может быть отрицательной")
        if self.score < 0:
            raise PortfolioConstraintError("Оценка программы не может быть отрицательной")


@dataclass(frozen=True)
class PortfolioConstraints:
    """Ограничения задачи выбора портфеля программ.

    - ``budget_rub`` — максимальная суммарная стоимость;
    - ``min_programs`` / ``max_programs`` — сколько программ нужно выбрать;
    - ``mandatory_ids`` — программы, которые обязаны войти в портфель.
    """

    budget_rub: int
    min_programs: int = 1
    max_programs: int = 3
    mandatory_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.budget_rub < 0:
            raise PortfolioConstraintError("Бюджет не может быть отрицательным")
        if self.min_programs < 0:
            raise PortfolioConstraintError("Минимальное число программ не может быть отрицательным")
        if self.max_programs < 1:
            raise PortfolioConstraintError("Максимальное число программ должно быть положительным")
        if self.max_programs < self.min_programs:
            raise PortfolioConstraintError(
                "Максимальное число программ не может быть меньше минимального"
            )


@dataclass(frozen=True)
class SelectedProgram:
    """Программа, включённая в оптимальный портфель."""

    option_id: str
    name: str
    score: float
    cost_rub: int


@dataclass(frozen=True)
class PortfolioSolution:
    """Результат решения задачи выбора портфеля."""

    status: str  # "optimal" | "infeasible"
    method: str
    selected: tuple[SelectedProgram, ...] = ()
    total_score: float = 0.0
    total_cost_rub: int = 0
    message: str = ""

    @property
    def is_optimal(self) -> bool:
        return self.status == "optimal"
