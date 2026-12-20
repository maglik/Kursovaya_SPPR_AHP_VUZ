"""Unit of Work поверх SQLAlchemy: транзакция, репозитории, outbox событий."""

from __future__ import annotations

from types import TracebackType

from sqlalchemy.orm import Session, sessionmaker

from ahp_service.application.ports import EventBus
from ahp_service.domain.shared.events import DomainEvent
from ahp_service.infrastructure.db import repositories as repos


class SqlUnitOfWork:
    """Единица работы: сессия SQLAlchemy + репозитории + доставка событий после COMMIT.

    Порядок работы:
    1. ``with uow_factory() as uow:`` открывает сессию и создаёт репозитории.
    2. Сервис изменяет агрегаты, вызывает ``uow.tasks.save(...)`` и
       ``uow.collect(events)`` — события попадают в outbox-таблицу ``event_log``
       в той же транзакции.
    3. ``uow.commit()`` фиксирует транзакцию, после чего публикует события в шину.
       Если шина недоступна/обработчик упал, запись в ``event_log`` остаётся
       для повторной доставки.
    """

    def __init__(self, session_factory: sessionmaker[Session], bus: EventBus) -> None:
        self._session_factory = session_factory
        self._bus = bus
        self._session: Session | None = None
        self._pending: list[DomainEvent] = []

    def __enter__(self) -> SqlUnitOfWork:
        self._session = self._session_factory()
        self._pending = []
        self._bind(self._session)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        session = self._session
        self._session = None
        if session is None:
            return
        if exc_type is not None:
            session.rollback()
        session.close()

    def _bind(self, session: Session) -> None:
        self.users = repos.SqlUserRepository(session)
        self.profiles = repos.SqlProfileRepository(session)
        self.criteria = repos.SqlCriterionRepository(session)
        self.universities = repos.SqlUniversityRepository(session)
        self.programs = repos.SqlProgramRepository(session)
        self.reviews = repos.SqlReviewRepository(session)
        self.tasks = repos.SqlTaskRepository(session)
        self.scenarios = repos.SqlScenarioRepository(session)
        self.snapshots = repos.SqlSnapshotRepository(session)
        self.event_log = repos.SqlEventLogRepository(session)

    def collect(self, events: tuple[DomainEvent, ...] | list[DomainEvent]) -> None:
        session = self._require_session()
        for event in events:
            self.event_log.append(event)
            self._pending.append(event)
        session.flush()

    def commit(self) -> None:
        session = self._require_session()
        session.commit()
        pending = list(self._pending)
        self._pending.clear()
        if pending:
            self._bus.publish(pending)

    def rollback(self) -> None:
        session = self._require_session()
        session.rollback()
        self._pending.clear()

    def _require_session(self) -> Session:
        if self._session is None:
            raise RuntimeError("UnitOfWork используется вне контекстного менеджера")
        return self._session
