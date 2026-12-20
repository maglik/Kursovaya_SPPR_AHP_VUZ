"""Снимок расчёта AHP (история рейтингов) и доменное событие."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from ahp_service.domain.ahp.result import RankingResult
from ahp_service.domain.shared.events import DomainEvent


@dataclass(frozen=True)
class RankingSnapshot:
    """Сохранённый снимок расчёта: метод, результат и момент времени."""

    task_id: str
    method: str
    result: RankingResult
    id: int | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def winner_name(self) -> str | None:
        if not self.result.scores:
            return None
        return self.result.ranked()[0].alternative_name

    @property
    def winner_score(self) -> float | None:
        if not self.result.scores:
            return None
        return self.result.ranked()[0].score

    @property
    def is_consistent(self) -> bool:
        return self.result.is_consistent


@dataclass(frozen=True)
class RankingSnapshotSaved(DomainEvent):
    task_id: str
    snapshot_id: int | None
    method: str
    is_consistent: bool
