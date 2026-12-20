"""Подключение к БД, фабрика сессий и UnitOfWork."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ahp_service.application.ports import EventBus, UnitOfWork
from ahp_service.infrastructure.db.models import Base
from ahp_service.infrastructure.db.uow import SqlUnitOfWork

DEFAULT_DATABASE_URL = "sqlite:///./app_data/ahp.db"


def create_engine_for(url: str = DEFAULT_DATABASE_URL) -> Engine:
    connect_args: dict[str, object] = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    engine = create_engine(url, connect_args=connect_args, future=True)
    if url.startswith("sqlite"):
        # Внешние ключи и каскадное удаление в SQLite включаются на каждое соединение.
        @event.listens_for(engine, "connect")
        def _enable_foreign_keys(dbapi_connection, _connection_record) -> None:  # type: ignore[no-untyped-def]
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)


class UnitOfWorkFactory:
    """Фабрика UnitOfWork для внедрения в сервисы приложения."""

    def __init__(self, engine: Engine, bus: EventBus) -> None:
        self._engine = engine
        self._session_factory = create_session_factory(engine)
        self._bus = bus

    def __call__(self) -> UnitOfWork:
        return SqlUnitOfWork(self._session_factory, self._bus)

    def close(self) -> None:
        """Освободить соединения (важно для временных SQLite-файлов на Windows)."""
        self._engine.dispose()

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self._session_factory()
        try:
            yield session
        finally:
            session.close()


def init_database(engine: Engine) -> None:
    Base.metadata.create_all(engine)
