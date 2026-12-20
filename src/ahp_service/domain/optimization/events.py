"""Доменные события контекста Optimization."""

from __future__ import annotations

from dataclasses import dataclass

from ahp_service.domain.shared.events import DomainEvent


@dataclass(frozen=True)
class PortfolioSolved(DomainEvent):
    """Задача выбора портфеля программ решена оптимизатором."""

    task_id: str
    method: str
    status: str
    selected_count: int
    total_score: float
    total_cost_rub: int
