"""Обработчики доменных событий (подписчики шины)."""

from __future__ import annotations

import logging
from collections.abc import Callable

from ahp_service.domain.shared.events import DomainEvent

logger = logging.getLogger(__name__)


class ConsistencyNotificationHandler:
    """Фиксирует факты нарушения согласованности матриц (для UI и аудита)."""

    def __init__(self) -> None:
        self.violations: list[DomainEvent] = []

    def __call__(self, event: DomainEvent) -> None:
        self.violations.append(event)
        logger.info("Нарушение согласованности: %s", type(event).__name__)

    def last_for_task(self, task_id: str) -> DomainEvent | None:
        for event in reversed(self.violations):
            if getattr(event, "task_id", None) == task_id:
                return event
        return None


class RankingProjectionHandler:
    """Хранит последние рассчитанные рейтинги в памяти (read-модель для дашборда)."""

    def __init__(self) -> None:
        self.last: dict[str, DomainEvent] = {}

    def __call__(self, event: DomainEvent) -> None:
        task_id = getattr(event, "task_id", None)
        if task_id:
            self.last[task_id] = event


def build_logging_handler() -> Callable[[DomainEvent], None]:
    def handler(event: DomainEvent) -> None:
        logger.info("Доменное событие: %s", type(event).__name__)

    return handler
