"""Интеграционные тесты сценариев приложения: ошибки, удаление, роли."""

from __future__ import annotations

import pytest

from ahp_service.application.services.catalog import CatalogService
from ahp_service.application.services.identity import IdentityService
from ahp_service.application.services.tasks import NotFoundError, TaskService, ValidationError
from ahp_service.domain.identity import Roles


def test_identity_admin_operations(identity_service: IdentityService) -> None:
    user = identity_service.register("student2", "secret1", "Студент")
    assert len(identity_service.list_users()) == 1
    updated = identity_service.update_user_role(user.id or 0, Roles.ADMIN)
    assert updated.is_admin
    with pytest.raises(ValidationError):
        identity_service.update_user_role(user.id or 0, "unknown")
    with pytest.raises(NotFoundError):
        identity_service.update_user_role(9999, Roles.APPLICANT)
    with pytest.raises(ValidationError):
        identity_service.register("student2", "secret1")
    with pytest.raises(ValidationError):
        identity_service.register("ab", "secret1")
    with pytest.raises(ValidationError):
        identity_service.register("validname", "123")
    with pytest.raises(ValidationError):
        identity_service.register("validname2", "secret1", role="boss")
    identity_service.delete_user(user.id or 0)
    with pytest.raises(NotFoundError):
        identity_service.get_user(user.id or 0)
    existing = identity_service.register("profileuser", "secret1")
    profile = identity_service.save_profile(
        existing.id or 0,
        education="",
        preferred_directions="",
        preferred_city="",
        budget_rub=0,
        study_form="",
        priority_criteria="",
    )
    assert profile.study_form == "любая"
    with pytest.raises(ValidationError):
        identity_service.save_profile(
            existing.id or 0,
            education="",
            preferred_directions="",
            preferred_city="",
            budget_rub=-5,
            study_form="очная",
            priority_criteria="",
        )


def test_catalog_criteria_and_errors(catalog_service: CatalogService, seeded) -> None:
    with pytest.raises(ValidationError):
        catalog_service.create_criterion("", "X")
    with pytest.raises(ValidationError):
        catalog_service.create_criterion("x", "")
    with pytest.raises(ValidationError):
        catalog_service.create_criterion("x", "X", direction="bad")
    created = catalog_service.create_criterion("internships", "Стажировки")
    assert created.code == "internships"
    with pytest.raises(ValidationError):
        catalog_service.create_criterion("internships", "Дубль")
    with pytest.raises(NotFoundError):
        catalog_service.get_criterion(9999)
    with pytest.raises(NotFoundError):
        catalog_service.get_criterion_by_code("missing")
    with pytest.raises(ValidationError):
        catalog_service.update_criterion(created.id or 0, "")
    updated = catalog_service.update_criterion(created.id or 0, "Стажировки и практика", "Описание")
    assert updated.name == "Стажировки и практика"
    toggled = catalog_service.set_criterion_active(created.id or 0, False)
    assert not toggled.active
    with pytest.raises(NotFoundError):
        catalog_service.set_criterion_active(9999, True)
    # Нельзя отключить/удалить последний активный критерий.
    active = catalog_service.list_criteria(active_only=True)
    for criterion in active[1:]:
        catalog_service.set_criterion_active(criterion.id or 0, False)
    last = catalog_service.list_criteria(active_only=True)[0]
    with pytest.raises(ValidationError):
        catalog_service.set_criterion_active(last.id or 0, False)
    with pytest.raises(ValidationError):
        catalog_service.delete_criterion(last.id or 0)
    # Возвращаем остальные критерии в активное состояние и удаляем тестовый.
    for criterion in active[1:]:
        catalog_service.set_criterion_active(criterion.id or 0, True)
    catalog_service.delete_criterion(created.id or 0)
    with pytest.raises(NotFoundError):
        catalog_service.get_criterion(created.id or 0)


def test_catalog_universities_programs_reviews(catalog_service: CatalogService, seeded) -> None:
    with pytest.raises(ValidationError):
        catalog_service.create_university("", "Город")
    university = catalog_service.create_university("Вуз", "Город", 4.1, "https://x.ru")
    updated = catalog_service.update_university(
        university.id or 0, "Вуз 2", "Город 2", 4.5, "https://y.ru"
    )
    assert updated.name == "Вуз 2"
    with pytest.raises(NotFoundError):
        catalog_service.update_university(9999, "X", "Y")
    with pytest.raises(ValidationError):
        catalog_service.update_university(university.id or 0, "", "Город")
    with pytest.raises(NotFoundError):
        catalog_service.update_university(9999, "X", "Y")
    with pytest.raises(ValidationError):
        catalog_service.create_program(university_id=university.id or 0, title="")
    with pytest.raises(ValidationError):
        catalog_service.create_program(university_id=university.id or 0, title="P", tuition_rub=-1)
    with pytest.raises(ValidationError):
        catalog_service.create_program(
            university_id=university.id or 0, title="P", duration_years=0
        )
    with pytest.raises(NotFoundError):
        catalog_service.create_program(university_id=9999, title="P")
    program = catalog_service.create_program(
        university_id=university.id or 0,
        title="Программа",
        tuition_rub=100,
        city="Город",
        dormitory=True,
    )
    with pytest.raises(NotFoundError):
        catalog_service.get_program(9999)
    with pytest.raises(NotFoundError):
        catalog_service.get_program_detail(9999)
    with pytest.raises(NotFoundError):
        catalog_service.update_program(9999, title="X")
    with pytest.raises(ValidationError):
        catalog_service.update_program(program.id or 0, title="  ")
    with pytest.raises(ValidationError):
        catalog_service.update_program(program.id or 0, tuition_rub=-10)
    with pytest.raises(ValidationError):
        catalog_service.update_program(program.id or 0, tuition_rub="abc")
    with pytest.raises(ValidationError):
        catalog_service.add_review(program.id or 0, "", 5)
    with pytest.raises(ValidationError):
        catalog_service.add_review(program.id or 0, "Автор", 0)
    with pytest.raises(NotFoundError):
        catalog_service.add_review(9999, "Автор", 5)
    review = catalog_service.add_review(program.id or 0, "Автор", 4, "Хорошо")
    detail = catalog_service.get_program_detail(program.id or 0)
    assert detail.rating == 4.0
    catalog_service.delete_review(review.id or 0)
    assert catalog_service.get_program_detail(program.id or 0).reviews == []
    with pytest.raises(NotFoundError):
        catalog_service.archive_program(9999)
    catalog_service.delete_program(program.id or 0)
    with pytest.raises(NotFoundError):
        catalog_service.get_program(program.id or 0)
    catalog_service.delete_university(university.id or 0)


def test_task_service_commands_and_errors(
    task_service: TaskService, catalog_service: CatalogService, seeded
) -> None:
    owner = "applicant-1"
    with pytest.raises(ValidationError):
        task_service.create_task(owner, "  ", ["reputation"], [("1", "A"), ("2", "B")])
    with pytest.raises(ValidationError):
        task_service.create_task(owner, "T", [], [("1", "A"), ("2", "B")])
    with pytest.raises(ValidationError):
        task_service.create_task(owner, "T", ["reputation"], [])

    task = task_service.create_task(
        owner,
        "Задача",
        ["reputation", "tuition", "location"],
        [("1", "ЛЭТИ"), ("2", "ИТМО")],
    )
    # Суждения и сброс.
    task_service.set_criteria_judgement(owner, task.id, 0, 1, 3)
    task_service.reset_criteria_judgement(owner, task.id, 0, 1)
    task_service.set_alternative_judgement(owner, task.id, "tuition", 0, 1, 2)
    task_service.reset_alternative_judgement(owner, task.id, "tuition", 0, 1)
    # Критерии и альтернативы.
    task_service.add_criterion(owner, task.id, "career")
    task_service.remove_criterion(owner, task.id, "career")
    task_service.add_alternative(owner, task.id, "3", "СПбПУ")
    task_service.remove_alternative(owner, task.id, "3")
    # Ошибки доступа и методов.
    with pytest.raises(NotFoundError):
        task_service.set_criteria_judgement("other", task.id, 0, 1, 2)
    with pytest.raises(ValidationError):
        task_service.calculate(owner, task.id, "unknown")
    result = task_service.calculate(owner, task.id, "geometric")
    assert result.is_consistent
    snapshots = task_service.list_snapshots(owner, task.id)
    assert len(snapshots) == 1
    snapshot = task_service.get_snapshot(owner, task.id, snapshots[0].id or 0)
    assert snapshot.method == "geometric"
    with pytest.raises(NotFoundError):
        task_service.get_snapshot(owner, task.id, 9999)
    with pytest.raises(NotFoundError):
        task_service.list_snapshots("other", task.id)

    # Сценарии.
    with pytest.raises(ValidationError):
        task_service.save_scenario(owner, task.id, "  ")
    with pytest.raises(ValidationError):
        task_service.save_scenario(owner, task.id, "Сценарий")
    user_task = task_service.create_task(
        "1", "Задача пользователя", ["reputation"], [("1", "ЛЭТИ"), ("2", "ИТМО")]
    )
    scenario = task_service.save_scenario("1", user_task.id, "Мой сценарий")
    assert task_service.list_scenarios(1)[0].id == scenario.id
    with pytest.raises(NotFoundError):
        task_service.delete_scenario(1, 9999)
    task_service.delete_scenario(1, scenario.id or 0)
    assert task_service.list_scenarios(1) == []
    task_service.delete_task("1", user_task.id)

    task_service.delete_task(owner, task.id)
    with pytest.raises(NotFoundError):
        task_service.get_task(owner, task.id)
    del catalog_service
