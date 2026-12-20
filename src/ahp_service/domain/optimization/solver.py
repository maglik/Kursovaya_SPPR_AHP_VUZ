"""Порт решателя задачи выбора портфеля."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from ahp_service.domain.optimization.entities import (
    PortfolioConstraints,
    PortfolioSolution,
    ProgramOption,
)


class PortfolioSolver(Protocol):
    """Интерфейс решателя задачи MILO выбора портфеля программ."""

    @property
    def method(self) -> str: ...

    def solve(
        self,
        options: Sequence[ProgramOption],
        constraints: PortfolioConstraints,
    ) -> PortfolioSolution: ...
