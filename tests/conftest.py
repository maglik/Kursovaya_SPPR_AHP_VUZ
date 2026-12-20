"""Фикстуры интеграционных тестов: SQLite в памяти, шина событий, UnitOfWork."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from ahp_service.application.ports import UnitOfWork
from ahp_service.application.services.catalog import CatalogService
from ahp_service.application.services.identity import IdentityService
from ahp_service.application.services.tasks import TaskService
from ahp_service.infrastructure.db.engine import UnitOfWorkFactory
from ahp_service.infrastructure.db.models import Base
from ahp_service.infrastructure.db.seed import ensure_users, seed_database
from ahp_service.infrastructure.events import InProcessEventBus
from ahp_service.infrastructure.security import PasswordHasher


@pytest.fixture()
def engine() -> Iterator[Engine]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _connection_record) -> None:  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def bus() -> InProcessEventBus:
    return InProcessEventBus()


@pytest.fixture()
def hasher() -> PasswordHasher:
    return PasswordHasher()


@pytest.fixture()
def uow_factory(engine: Engine, bus: InProcessEventBus) -> UnitOfWorkFactory:
    return UnitOfWorkFactory(engine, bus)


@pytest.fixture()
def seeded(uow_factory: UnitOfWorkFactory, engine: Engine, hasher: PasswordHasher) -> None:
    seed_database(uow_factory, hasher)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    with session_factory() as session:
        ensure_users(session, hasher)


@pytest.fixture()
def identity_service(uow_factory: UnitOfWorkFactory, hasher: PasswordHasher) -> IdentityService:
    return IdentityService(uow_factory, hasher)


@pytest.fixture()
def catalog_service(uow_factory: UnitOfWorkFactory) -> CatalogService:
    return CatalogService(uow_factory)


@pytest.fixture()
def task_service(uow_factory: UnitOfWorkFactory) -> TaskService:
    return TaskService(uow_factory)


@pytest.fixture()
def sample_uow(uow_factory: UnitOfWorkFactory) -> UnitOfWork:
    return uow_factory()
