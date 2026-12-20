"""Сценарии контекста AHP: задачи выбора, матрицы, расчёт рейтинга."""

from __future__ import annotations

import uuid
from fractions import Fraction

from ahp_service.application.dto import ConsistencyView, RankingRow, RankingView, TaskSummary
from ahp_service.application.ports import UnitOfWorkFactory
from ahp_service.domain.ahp.result import RankingResult
from ahp_service.domain.ahp.snapshot import RankingSnapshot, RankingSnapshotSaved
from ahp_service.domain.ahp.task import ComparisonTask
from ahp_service.domain.decision import Scenario
from ahp_service.domain.shared.errors import DomainError


class NotFoundError(DomainError):
    """Запись не найдена или недоступна пользователю."""


class ValidationError(DomainError):
    """Некорректные входные данные сценария."""


class TaskService:
    """Сценарии работы с задачами выбора AHP.

    Создание задачи, ввод и сброс суждений, управление критериями и
    альтернативами, расчёт рейтинга со снимком истории, а также сценарии
    (сохранённые задачи) пользователя.
    """

    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    # ------------------------------------------------------------------ #
    # Чтение
    # ------------------------------------------------------------------ #
    def list_tasks(self, owner_id: str) -> list[TaskSummary]:
        with self._uow_factory() as uow:
            tasks = uow.tasks.list_by_owner(owner_id)
            return [self._summary(task) for task in tasks]

    def get_task(self, owner_id: str, task_id: str) -> ComparisonTask:
        with self._uow_factory() as uow:
            task = uow.tasks.get(task_id)
            if task is None or task.owner_id != owner_id:
                raise NotFoundError("Задача выбора не найдена")
            return task

    # ------------------------------------------------------------------ #
    # Команды
    # ------------------------------------------------------------------ #
    def create_task(
        self,
        owner_id: str,
        title: str,
        criteria: list[str],
        alternatives: list[tuple[str, str]],
    ) -> ComparisonTask:
        title = title.strip()
        if not title:
            raise ValidationError("Укажите название задачи")
        if not criteria:
            raise ValidationError("Выберите хотя бы один критерий")
        if not alternatives:
            raise ValidationError("Выберите хотя бы одну программу магистратуры")
        task = ComparisonTask.create(
            task_id=uuid.uuid4().hex,
            owner_id=owner_id,
            title=title,
            criteria=tuple(criteria),
            alternatives=tuple(alternatives),
        )
        events = task.pull_events()
        with self._uow_factory() as uow:
            uow.tasks.add(task)
            uow.collect(events)
            uow.commit()
        return task

    def set_criteria_judgement(
        self, owner_id: str, task_id: str, i: int, j: int, value: Fraction | int | str
    ) -> ComparisonTask:
        with self._uow_factory() as uow:
            task = self._require(uow, owner_id, task_id)
            task.set_criteria_judgement(i, j, value)
            uow.tasks.save(task)
            uow.collect(task.pull_events())
            uow.commit()
            return task

    def reset_criteria_judgement(
        self, owner_id: str, task_id: str, i: int, j: int
    ) -> ComparisonTask:
        with self._uow_factory() as uow:
            task = self._require(uow, owner_id, task_id)
            task.reset_criteria_judgement(i, j)
            uow.tasks.save(task)
            uow.commit()
            return task

    def set_alternative_judgement(
        self,
        owner_id: str,
        task_id: str,
        criterion: str,
        i: int,
        j: int,
        value: Fraction | int | str,
    ) -> ComparisonTask:
        with self._uow_factory() as uow:
            task = self._require(uow, owner_id, task_id)
            task.set_alternative_judgement(criterion, i, j, value)
            uow.tasks.save(task)
            uow.collect(task.pull_events())
            uow.commit()
            return task

    def reset_alternative_judgement(
        self, owner_id: str, task_id: str, criterion: str, i: int, j: int
    ) -> ComparisonTask:
        with self._uow_factory() as uow:
            task = self._require(uow, owner_id, task_id)
            task.reset_alternative_judgement(criterion, i, j)
            uow.tasks.save(task)
            uow.commit()
            return task

    def add_criterion(self, owner_id: str, task_id: str, code: str) -> ComparisonTask:
        with self._uow_factory() as uow:
            task = self._require(uow, owner_id, task_id)
            task.add_criterion(code)
            uow.tasks.save(task)
            uow.collect(task.pull_events())
            uow.commit()
            return task

    def remove_criterion(self, owner_id: str, task_id: str, code: str) -> ComparisonTask:
        with self._uow_factory() as uow:
            task = self._require(uow, owner_id, task_id)
            task.remove_criterion(code)
            uow.tasks.save(task)
            uow.collect(task.pull_events())
            uow.commit()
            return task

    def add_alternative(
        self, owner_id: str, task_id: str, alternative_id: str, name: str
    ) -> ComparisonTask:
        with self._uow_factory() as uow:
            task = self._require(uow, owner_id, task_id)
            task.add_alternative(alternative_id, name)
            uow.tasks.save(task)
            uow.collect(task.pull_events())
            uow.commit()
            return task

    def remove_alternative(
        self, owner_id: str, task_id: str, alternative_id: str
    ) -> ComparisonTask:
        with self._uow_factory() as uow:
            task = self._require(uow, owner_id, task_id)
            task.remove_alternative(alternative_id)
            uow.tasks.save(task)
            uow.collect(task.pull_events())
            uow.commit()
            return task

    def calculate(self, owner_id: str, task_id: str, method: str = "normalize") -> RankingResult:
        if method not in ("normalize", "eigenvector", "geometric"):
            raise ValidationError(f"Неизвестный метод расчёта: {method!r}")
        with self._uow_factory() as uow:
            task = self._require(uow, owner_id, task_id)
            result = task.calculate(method)
            events = list(task.pull_events())
            uow.tasks.save(task)
            snapshot = uow.snapshots.add(
                RankingSnapshot(
                    task_id=task.id,
                    method=method,
                    result=result,
                )
            )
            events.append(
                RankingSnapshotSaved(
                    task_id=task.id,
                    snapshot_id=snapshot.id,
                    method=method,
                    is_consistent=result.is_consistent,
                )
            )
            uow.collect(events)
            uow.commit()
            return result

    def list_snapshots(self, owner_id: str, task_id: str, limit: int = 50) -> list[RankingSnapshot]:
        with self._uow_factory() as uow:
            self._require(uow, owner_id, task_id)
            return uow.snapshots.list_by_task(task_id, limit=limit)

    def get_snapshot(self, owner_id: str, task_id: str, snapshot_id: int) -> RankingSnapshot:
        with self._uow_factory() as uow:
            self._require(uow, owner_id, task_id)
            snapshot = uow.snapshots.get(snapshot_id)
            if snapshot is None or snapshot.task_id != task_id:
                raise NotFoundError("Снимок расчёта не найден")
            return snapshot

    def delete_task(self, owner_id: str, task_id: str) -> None:
        with self._uow_factory() as uow:
            self._require(uow, owner_id, task_id)
            uow.tasks.delete(task_id)
            uow.commit()

    # ------------------------------------------------------------------ #
    # Сценарии (сохранённые задачи выбора)
    # ------------------------------------------------------------------ #
    def list_scenarios(self, user_id: int) -> list[Scenario]:
        with self._uow_factory() as uow:
            return uow.scenarios.list_by_user(user_id)

    def save_scenario(self, owner_id: str, task_id: str, name: str) -> Scenario:
        name = name.strip()
        if not name:
            raise ValidationError("Укажите название сценария")
        try:
            user_id = int(owner_id)
        except ValueError as exc:
            raise ValidationError(
                "Сценарии доступны только зарегистрированным пользователям"
            ) from exc
        with self._uow_factory() as uow:
            task = self._require(uow, owner_id, task_id)
            scenario = uow.scenarios.add(Scenario(user_id=user_id, name=name, task_id=task.id))
            uow.commit()
            return scenario

    def delete_scenario(self, user_id: int, scenario_id: int) -> None:
        with self._uow_factory() as uow:
            scenario = uow.scenarios.get(scenario_id)
            if scenario is None or scenario.user_id != user_id:
                raise NotFoundError("Сценарий не найден")
            uow.scenarios.delete(scenario_id)
            uow.commit()

    # ------------------------------------------------------------------ #
    # Представления
    # ------------------------------------------------------------------ #
    @staticmethod
    def to_view(result: RankingResult) -> RankingView:
        rows = [
            RankingRow(
                alternative_id=item.alternative_id,
                alternative_name=item.alternative_name,
                score=item.score,
                rank=item.rank,
                contributions=dict(item.contributions),
            )
            for item in result.ranked()
        ]
        return RankingView(
            method=result.method,
            is_consistent=result.is_consistent,
            criteria_weights=result.criteria_weights.as_dict(),
            criteria_consistency=ConsistencyView(
                lambda_max=result.criteria_consistency.lambda_max,
                consistency_index=result.criteria_consistency.consistency_index,
                consistency_ratio=result.criteria_consistency.consistency_ratio,
                is_consistent=result.criteria_consistency.is_consistent,
            ),
            local_consistency={
                code: ConsistencyView(
                    lambda_max=report.lambda_max,
                    consistency_index=report.consistency_index,
                    consistency_ratio=report.consistency_ratio,
                    is_consistent=report.is_consistent,
                )
                for code, report in result.local_consistency
            },
            local_weights={code: vector.as_dict() for code, vector in result.local_priorities},
            rows=rows,
        )

    # ------------------------------------------------------------------ #
    # Вспомогательные методы
    # ------------------------------------------------------------------ #
    @staticmethod
    def _require(uow, owner_id: str, task_id: str) -> ComparisonTask:
        task = uow.tasks.get(task_id)
        if task is None or task.owner_id != owner_id:
            raise NotFoundError("Задача выбора не найдена")
        return task

    @staticmethod
    def _summary(task: ComparisonTask) -> TaskSummary:
        winner = None
        if task.result is not None and task.result.scores:
            winner = task.result.ranked()[0].alternative_name
        return TaskSummary(
            id=task.id,
            title=task.title,
            criteria_count=len(task.criteria),
            alternatives_count=len(task.alternatives),
            has_result=task.result is not None,
            winner_name=winner,
        )
