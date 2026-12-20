"""Результат ранжирования — объект-значение AHP."""

from __future__ import annotations

from dataclasses import dataclass

from ahp_service.domain.ahp.consistency import ConsistencyReport
from ahp_service.domain.ahp.primitives import PriorityVector


@dataclass(frozen=True)
class AlternateScore:
    """Итоговая оценка альтернативы и вклад каждого критерия."""

    alternative_id: str
    alternative_name: str
    score: float
    rank: int
    contributions: tuple[tuple[str, float], ...]

    def contribution(self, criterion: str) -> float:
        for code, value in self.contributions:
            if code == criterion:
                return value
        return 0.0


@dataclass(frozen=True)
class RankingResult:
    """Снимок расчёта AHP: веса, локальные приоритеты, согласованность, рейтинг."""

    method: str
    criteria_weights: PriorityVector
    criteria_consistency: ConsistencyReport
    local_priorities: tuple[tuple[str, PriorityVector], ...]
    local_consistency: tuple[tuple[str, ConsistencyReport], ...]
    scores: tuple[AlternateScore, ...]
    is_consistent: bool

    def consistency_of(self, criterion: str) -> ConsistencyReport | None:
        for code, report in self.local_consistency:
            if code == criterion:
                return report
        return None

    def local_of(self, criterion: str) -> PriorityVector | None:
        for code, vector in self.local_priorities:
            if code == criterion:
                return vector
        return None

    def ranked(self) -> tuple[AlternateScore, ...]:
        return tuple(sorted(self.scores, key=lambda item: item.rank))
