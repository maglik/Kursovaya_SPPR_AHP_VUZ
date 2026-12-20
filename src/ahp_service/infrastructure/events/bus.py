"""In-process шина доменных событий."""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable

from ahp_service.domain.shared.events import DomainEvent

logger = logging.getLogger(__name__)


class InProcessEventBus:
    """Синхронная шина: доставляет событие подписчикам по типу и базовым классам."""

    def __init__(self) -> None:
        self._handlers: dict[type[DomainEvent], list[Callable[[DomainEvent], None]]] = defaultdict(
            list
        )
        self.published: list[DomainEvent] = []

    def subscribe(
        self, event_type: type[DomainEvent], handler: Callable[[DomainEvent], None]
    ) -> None:
        self._handlers[event_type].append(handler)

    def publish(self, events: list[DomainEvent] | tuple[DomainEvent, ...]) -> None:
        for event in events:
            self.published.append(event)
            for event_type in type(event).__mro__:
                if not issubclass(event_type, DomainEvent):
                    continue
                for handler in self._handlers.get(event_type, []):
                    try:
                        handler(event)
                    except Exception:  # noqa: BLE001 - ошибка обработчика не должна ломать запись
                        logger.exception(
                            "Ошибка обработчика %s для события %s",
                            handler,
                            type(event).__name__,
                        )
