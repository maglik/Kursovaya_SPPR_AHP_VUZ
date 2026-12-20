"""Контекст Decision: сохранённые сценарии выбора."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass
class Scenario:
    """Именованный сценарий пользователя: ссылка на задачу AHP."""

    user_id: int
    name: str
    task_id: str
    id: int | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
