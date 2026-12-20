"""Создание и настройка FastAPI-приложения (презентационный слой)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from ahp_service.application.handlers import (
    ConsistencyNotificationHandler,
    RankingProjectionHandler,
    build_logging_handler,
)
from ahp_service.application.services.catalog import CatalogService
from ahp_service.application.services.identity import IdentityService
from ahp_service.application.services.portfolio import PortfolioService
from ahp_service.application.services.tasks import TaskService
from ahp_service.domain.ahp.task import ConsistencyViolated, RankingCalculated
from ahp_service.domain.optimization import PortfolioSolved
from ahp_service.infrastructure.db.engine import (
    DEFAULT_DATABASE_URL,
    UnitOfWorkFactory,
    create_engine_for,
    init_database,
)
from ahp_service.infrastructure.db.seed import ensure_users, seed_database
from ahp_service.infrastructure.events import InProcessEventBus
from ahp_service.infrastructure.security import PasswordHasher
from ahp_service.presentation.templating import format_money, format_number, format_percent

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"


def build_services(
    database_url: str = DEFAULT_DATABASE_URL,
    seed: bool = True,
    bus: InProcessEventBus | None = None,
) -> tuple[
    UnitOfWorkFactory,
    InProcessEventBus,
    IdentityService,
    CatalogService,
    TaskService,
    PortfolioService,
]:
    """Собрать граф зависимостей приложения."""
    event_bus = bus or InProcessEventBus()
    engine = create_engine_for(database_url)
    init_database(engine)
    uow_factory = UnitOfWorkFactory(engine, event_bus)
    hasher = PasswordHasher()
    if seed:
        seed_database(uow_factory, hasher)
        with uow_factory.session() as session:
            ensure_users(session, hasher)

    consistency_handler = ConsistencyNotificationHandler()
    ranking_handler = RankingProjectionHandler()
    logging_handler = build_logging_handler()
    event_bus.subscribe(ConsistencyViolated, consistency_handler)
    event_bus.subscribe(RankingCalculated, ranking_handler)
    event_bus.subscribe(RankingCalculated, logging_handler)
    event_bus.subscribe(PortfolioSolved, logging_handler)

    identity = IdentityService(uow_factory, hasher)
    catalog = CatalogService(uow_factory)
    tasks = TaskService(uow_factory)
    portfolio = PortfolioService(uow_factory)
    return uow_factory, event_bus, identity, catalog, tasks, portfolio


def create_app(
    database_url: str = DEFAULT_DATABASE_URL,
    seed: bool = True,
    secret_key: str = "change-me-in-production",
) -> FastAPI:
    uow_factory, bus, identity, catalog, tasks, portfolio = build_services(database_url, seed=seed)

    app = FastAPI(title="Kursovaya_SPPR_AHP_VUZ", version="0.1.0")
    app.add_middleware(
        SessionMiddleware,
        secret_key=secret_key,
        same_site="lax",
        https_only=False,
    )
    app.state.uow_factory = uow_factory
    app.state.bus = bus
    app.state.identity = identity
    app.state.catalog = catalog
    app.state.tasks = tasks
    app.state.portfolio = portfolio
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
    templates.env.filters["money"] = format_money
    templates.env.filters["percent"] = format_percent
    templates.env.filters["num"] = format_number
    from ahp_service.domain.ahp.saaty import format_saaty

    templates.env.filters["saaty"] = format_saaty
    app.state.templates = templates
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    from ahp_service.presentation.api import router as api_router
    from ahp_service.presentation.web import router as web_router

    app.include_router(web_router)
    app.include_router(api_router, prefix="/api")
    return app


def services_of(request) -> tuple[IdentityService, CatalogService, TaskService]:
    state = request.app.state
    return state.identity, state.catalog, state.tasks


def iter_apps() -> Iterator[FastAPI]:  # pragma: no cover - служебная функция
    yield create_app()
