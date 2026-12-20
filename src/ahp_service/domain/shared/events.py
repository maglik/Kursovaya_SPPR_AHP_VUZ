"""Базовый класс доменных событий."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4


def _utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class DomainEvent:
    """Неизменяемый факт, произошедший в домене.

    Служебные поля объявлены kw_only, чтобы наследники могли добавлять
    собственные обязательные поля без конфликтов порядка аргументов.
    """

    event_id: str = field(default_factory=lambda: uuid4().hex, kw_only=True)
    occurred_at: datetime = field(default_factory=_utcnow, kw_only=True)
