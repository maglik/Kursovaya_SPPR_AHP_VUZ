"""Интеграционные тесты инфраструктуры: репозитории, UoW, outbox, шина событий."""

from __future__ import annotations

from ahp_service.application.services.catalog import CatalogService
from ahp_service.application.services.identity import IdentityService
from ahp_service.application.services.tasks import NotFoundError, TaskService
from ahp_service.domain.ahp.matrix import PairwiseMatrix
from ahp_service.domain.ahp.task import (
    ComparisonTaskCreated,
    CriteriaMatrixChanged,
    RankingCalculated,
)
from ahp_service.infrastructure.db.engine import UnitOfWorkFactory
from ahp_service.infrastructure.db.seed import seed_database
from ahp_service.infrastructure.events import InProcessEventBus


def test_seed_creates_catalog_and_users(
    catalog_service: CatalogService, identity_service: IdentityService, seeded
) -> None:
    criteria = catalog_service.list_criteria(active_only=True)
    assert len(criteria) == 8
    assert [criterion.code for criterion in criteria] == [
        "reputation",
        "tuition",
        "location",
        "curriculum",
        "reviews",
        "career",
        "scholarships",
        "international",
    ]
    programs = catalog_service.list_programs()
    assert len(programs) == 4
    assert all(program.university_name for program in programs)
    admin = identity_service.authenticate("admin", "admin123")
    assert admin is not None and admin.is_admin
    applicant = identity_service.authenticate("applicant", "applicant123")
    assert applicant is not None and not applicant.is_admin


def test_seed_adds_missing_default_criteria(
    catalog_service: CatalogService, uow_factory: UnitOfWorkFactory, seeded
) -> None:
    """Повторный сид на старой базе добавляет только новые критерии, без дублей."""
    for code in ("scholarships", "international"):
        criterion = catalog_service.get_criterion_by_code(code)
        catalog_service.delete_criterion(criterion.id or 0)
    assert len(catalog_service.list_criteria()) == 6

    seed_database(uow_factory)
    criteria = catalog_service.list_criteria(active_only=True)
    assert len(criteria) == 8
    assert [criterion.code for criterion in criteria][-2:] == ["scholarships", "international"]

    seed_database(uow_factory)
    assert len(catalog_service.list_criteria()) == 8
    assert len(catalog_service.list_programs()) == 4


def test_register_and_authenticate(identity_service: IdentityService) -> None:
    user = identity_service.register("Student", "secret1", "Иван")
    assert user.id is not None
    assert user.username == "student"
    assert identity_service.authenticate("STUDENT", "secret1") is not None
    assert identity_service.authenticate("student", "wrong") is None


def test_profile_round_trip(identity_service: IdentityService) -> None:
    user = identity_service.register("student", "secret1")
    profile = identity_service.save_profile(
        user.id or 0,
        education="Прикладная математика",
        preferred_directions="ИИ, СППР",
        preferred_city="Санкт-Петербург",
        budget_rub=300000,
        study_form="очная",
        priority_criteria="reputation,career",
    )
    loaded = identity_service.get_profile(user.id or 0)
    assert profile.budget_rub == 300000
    assert loaded.education == "Прикладная математика"
    assert loaded.priority_criteria == "reputation,career"


def test_catalog_crud(catalog_service: CatalogService, seeded) -> None:
    university = catalog_service.create_university("Тестовый вуз", "Казань", 4.2)
    program = catalog_service.create_program(
        university_id=university.id or 0,
        title="Тестовая программа",
        tuition_rub=100000,
        city="Казань",
    )
    catalog_service.add_review(program.id or 0, "Автор", 5, "Отличная программа")
    detail = catalog_service.get_program_detail(program.id or 0)
    assert detail.rating == 5.0
    assert len(detail.reviews) == 1
    catalog_service.update_program(program.id or 0, tuition_rub=120000)
    assert catalog_service.get_program(program.id or 0).tuition_rub == 120000
    catalog_service.archive_program(program.id or 0)
    assert all(item.id != program.id for item in catalog_service.list_programs())
    assert any(
        item.id == program.id for item in catalog_service.list_programs(include_archived=True)
    )


def test_task_round_trip_and_events(
    task_service: TaskService, seeded, bus: InProcessEventBus
) -> None:
    owner = "applicant-1"
    task = task_service.create_task(
        owner,
        "Выбор магистратуры",
        ["reputation", "tuition", "location"],
        [("1", "ЛЭТИ"), ("2", "ИТМО")],
    )
    assert any(isinstance(event, ComparisonTaskCreated) for event in bus.published)

    task_service.set_criteria_judgement(owner, task.id, 0, 1, 3)
    task_service.set_criteria_judgement(owner, task.id, 0, 2, 2)
    task_service.set_criteria_judgement(owner, task.id, 1, 2, "1/2")
    for criterion in ("reputation", "tuition", "location"):
        task_service.set_alternative_judgement(owner, task.id, criterion, 0, 1, 2)

    loaded = task_service.get_task(owner, task.id)
    assert loaded.criteria == ("reputation", "tuition", "location")
    assert loaded.criteria_matrix is not None
    assert loaded.criteria_matrix.value(0, 1) == 3
    assert loaded.alternative_matrices["tuition"].value(0, 1) == 2

    result = task_service.calculate(owner, task.id)
    assert result.is_consistent
    assert any(isinstance(event, RankingCalculated) for event in bus.published)
    assert any(isinstance(event, CriteriaMatrixChanged) for event in bus.published)

    summary = task_service.list_tasks(owner)[0]
    assert summary.has_result
    assert summary.winner_name is not None


def test_foreign_task_is_hidden(task_service: TaskService, seeded) -> None:
    task = task_service.create_task("owner-a", "Задача", ["reputation"], [("1", "A"), ("2", "B")])
    try:
        task_service.get_task("owner-b", task.id)
    except NotFoundError:
        pass
    else:  # pragma: no cover
        raise AssertionError("Чужая задача должна быть недоступна")


def test_event_log_outbox_deduplicates(
    uow_factory: UnitOfWorkFactory, task_service: TaskService, seeded
) -> None:
    task = task_service.create_task("owner", "Задача", ["reputation"], [("1", "A"), ("2", "B")])
    with uow_factory() as uow:
        recent = uow.event_log.list_recent()
        assert any(entry["event_type"] == "ComparisonTaskCreated" for entry in recent)
        event_id = recent[0]["event_id"]
        assert isinstance(event_id, str)
        assert uow.event_log.exists(event_id)
    # Повторное добавление того же события не создаёт дубликат.
    with uow_factory() as uow:
        from ahp_service.domain.shared.events import DomainEvent

        uow.event_log.append(DomainEvent(event_id=event_id))
        assert len([e for e in uow.event_log.list_recent() if e["event_id"] == event_id]) == 1
    del task


def test_bus_dispatches_to_typed_handlers(bus: InProcessEventBus) -> None:
    received: list[str] = []
    bus.subscribe(ComparisonTaskCreated, lambda event: received.append(type(event).__name__))
    bus.publish([ComparisonTaskCreated(task_id="t-1", title="x")])
    assert received == ["ComparisonTaskCreated"]


def test_handler_failure_does_not_break_publish(bus: InProcessEventBus) -> None:
    calls: list[str] = []
    bus.subscribe(ComparisonTaskCreated, lambda event: 1 / 0)
    bus.subscribe(ComparisonTaskCreated, lambda event: calls.append("ok"))
    bus.publish([ComparisonTaskCreated(task_id="t-1", title="x")])
    assert calls == ["ok"]


def test_matrix_serialization_round_trip() -> None:
    from ahp_service.infrastructure.db import serialization

    matrix = PairwiseMatrix.from_rows(
        ("a", "b", "c"), [["1", "3", "1/5"], ["1/3", "1", "2"], ["5", "1/2", "1"]]
    )
    restored = serialization.load_matrix(serialization.dump_matrix(matrix))
    assert restored == matrix


def test_legacy_task_without_some_matrices_is_completed_with_identity(
    uow_factory: UnitOfWorkFactory, seeded
) -> None:
    """Задача, сохранённая до появления матриц по умолчанию, всё равно считается."""
    import json

    from ahp_service.infrastructure.db.models import TaskRow

    with uow_factory() as uow:
        session = uow.tasks._session  # noqa: SLF001 - проверка восстановления строки БД
        session.add(
            TaskRow(
                id="legacy-task",
                owner_id="applicant-1",
                title="Старая задача",
                criteria_json=json.dumps(["reputation", "tuition"]),
                alternatives_json=json.dumps([["1", "ЛЭТИ"], ["2", "ИТМО"]]),
                criteria_matrix_json=None,
                alternative_matrices_json="{}",
                result_json=None,
            )
        )
        session.flush()
        uow.commit()
    with uow_factory() as uow:
        task = uow.tasks.get("legacy-task")
        assert task is not None
        assert task.criteria_matrix is not None
        assert set(task.alternative_matrices) == {"reputation", "tuition"}
        result = task.calculate()
        assert result.is_consistent
        assert len(result.scores) == 2
