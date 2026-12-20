"""Репозитории SQLAlchemy: реализация портов слоя приложения."""

from __future__ import annotations

import json
from dataclasses import fields
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ahp_service.domain.ahp.matrix import PairwiseMatrix
from ahp_service.domain.ahp.snapshot import RankingSnapshot
from ahp_service.domain.ahp.task import ComparisonTask
from ahp_service.domain.catalog import Criterion, MasterProgram, Review, University
from ahp_service.domain.decision import Scenario
from ahp_service.domain.identity import ApplicantProfile, User
from ahp_service.domain.shared.events import DomainEvent
from ahp_service.infrastructure.db import serialization
from ahp_service.infrastructure.db.models import (
    CriterionRow,
    EventLogRow,
    ProfileRow,
    ProgramRow,
    ReviewRow,
    ScenarioRow,
    SnapshotRow,
    TaskRow,
    UniversityRow,
    UserRow,
)


class SqlUserRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, user: User) -> User:
        row = UserRow(
            username=user.username,
            password_hash=user.password_hash,
            role=user.role,
            display_name=user.display_name,
            created_at=user.created_at,
        )
        self._session.add(row)
        self._session.flush()
        user.id = row.id
        return user

    def save(self, user: User) -> None:
        row = self._session.get(UserRow, user.id)
        if row is None:
            raise LookupError("Пользователь не найден")
        row.username = user.username
        row.password_hash = user.password_hash
        row.role = user.role
        row.display_name = user.display_name

    def get(self, user_id: int) -> User | None:
        row = self._session.get(UserRow, user_id)
        return _to_user(row) if row else None

    def get_by_username(self, username: str) -> User | None:
        row = self._session.scalar(select(UserRow).where(UserRow.username == username))
        return _to_user(row) if row else None

    def list_all(self) -> list[User]:
        rows = self._session.scalars(select(UserRow).order_by(UserRow.username)).all()
        return [_to_user(row) for row in rows]

    def delete(self, user_id: int) -> None:
        row = self._session.get(UserRow, user_id)
        if row is not None:
            self._session.delete(row)


class SqlProfileRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_user(self, user_id: int) -> ApplicantProfile | None:
        row = self._session.scalar(select(ProfileRow).where(ProfileRow.user_id == user_id))
        if row is None:
            return None
        return ApplicantProfile(
            id=row.id,
            user_id=row.user_id,
            education=row.education,
            preferred_directions=row.preferred_directions,
            preferred_city=row.preferred_city,
            budget_rub=row.budget_rub,
            study_form=row.study_form,
            priority_criteria=row.priority_criteria,
        )

    def save(self, profile: ApplicantProfile) -> ApplicantProfile:
        row = (
            self._session.get(ProfileRow, profile.id)
            if profile.id
            else self._session.scalar(
                select(ProfileRow).where(ProfileRow.user_id == profile.user_id)
            )
        )
        if row is None:
            row = ProfileRow(user_id=profile.user_id)
            self._session.add(row)
        row.education = profile.education
        row.preferred_directions = profile.preferred_directions
        row.preferred_city = profile.preferred_city
        row.budget_rub = profile.budget_rub
        row.study_form = profile.study_form
        row.priority_criteria = profile.priority_criteria
        self._session.flush()
        profile.id = row.id
        return profile


class SqlCriterionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, criterion: Criterion) -> Criterion:
        row = CriterionRow(
            code=criterion.code,
            name=criterion.name,
            description=criterion.description,
            direction=criterion.direction,
            active=criterion.active,
            sort_order=criterion.order,
        )
        self._session.add(row)
        self._session.flush()
        criterion.id = row.id
        return criterion

    def save(self, criterion: Criterion) -> None:
        row = self._session.get(CriterionRow, criterion.id)
        if row is None:
            raise LookupError("Критерий не найден")
        row.name = criterion.name
        row.description = criterion.description
        row.direction = criterion.direction
        row.active = criterion.active
        row.sort_order = criterion.order

    def get(self, criterion_id: int) -> Criterion | None:
        row = self._session.get(CriterionRow, criterion_id)
        return _to_criterion(row) if row else None

    def get_by_code(self, code: str) -> Criterion | None:
        row = self._session.scalar(select(CriterionRow).where(CriterionRow.code == code))
        return _to_criterion(row) if row else None

    def list(self, active_only: bool = False) -> list[Criterion]:
        statement = select(CriterionRow).order_by(CriterionRow.sort_order, CriterionRow.id)
        if active_only:
            statement = statement.where(CriterionRow.active.is_(True))
        return [_to_criterion(row) for row in self._session.scalars(statement)]

    def delete(self, criterion_id: int) -> None:
        row = self._session.get(CriterionRow, criterion_id)
        if row is not None:
            self._session.delete(row)


class SqlUniversityRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, university: University) -> University:
        row = UniversityRow(
            name=university.name,
            city=university.city,
            rating=university.rating,
            website=university.website,
        )
        self._session.add(row)
        self._session.flush()
        university.id = row.id
        return university

    def save(self, university: University) -> None:
        row = self._session.get(UniversityRow, university.id)
        if row is None:
            raise LookupError("Вуз не найден")
        row.name = university.name
        row.city = university.city
        row.rating = university.rating
        row.website = university.website

    def get(self, university_id: int) -> University | None:
        row = self._session.get(UniversityRow, university_id)
        return _to_university(row) if row else None

    def list(self) -> list[University]:
        rows = self._session.scalars(select(UniversityRow).order_by(UniversityRow.name))
        return [_to_university(row) for row in rows]

    def delete(self, university_id: int) -> None:
        row = self._session.get(UniversityRow, university_id)
        if row is not None:
            self._session.delete(row)


class SqlProgramRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, program: MasterProgram) -> MasterProgram:
        row = ProgramRow(
            university_id=program.university_id,
            title=program.title,
            direction=program.direction,
            description=program.description,
            curriculum=program.curriculum,
            requirements=program.requirements,
            study_form=program.study_form,
            duration_years=program.duration_years,
            tuition_rub=program.tuition_rub,
            city=program.city,
            dormitory=program.dormitory,
            teachers=program.teachers,
            career=program.career,
            url=program.url,
            archived=program.archived,
            created_at=program.created_at,
        )
        self._session.add(row)
        self._session.flush()
        program.id = row.id
        return program

    def save(self, program: MasterProgram) -> None:
        row = self._session.get(ProgramRow, program.id)
        if row is None:
            raise LookupError("Программа не найдена")
        for field in (
            "university_id",
            "title",
            "direction",
            "description",
            "curriculum",
            "requirements",
            "study_form",
            "duration_years",
            "tuition_rub",
            "city",
            "dormitory",
            "teachers",
            "career",
            "url",
            "archived",
        ):
            setattr(row, field, getattr(program, field))

    def get(self, program_id: int) -> MasterProgram | None:
        row = self._session.get(ProgramRow, program_id)
        return _to_program(row) if row else None

    def list(self, include_archived: bool = False) -> list[MasterProgram]:
        statement = select(ProgramRow).order_by(ProgramRow.title)
        if not include_archived:
            statement = statement.where(ProgramRow.archived.is_(False))
        return [_to_program(row) for row in self._session.scalars(statement)]

    def delete(self, program_id: int) -> None:
        row = self._session.get(ProgramRow, program_id)
        if row is not None:
            self._session.delete(row)


class SqlReviewRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, review: Review) -> Review:
        row = ReviewRow(
            program_id=review.program_id,
            author=review.author,
            rating=review.rating,
            text=review.text,
            created_at=review.created_at,
        )
        self._session.add(row)
        self._session.flush()
        review.id = row.id
        return review

    def get(self, review_id: int) -> Review | None:
        row = self._session.get(ReviewRow, review_id)
        return _to_review(row) if row else None

    def list_by_program(self, program_id: int) -> list[Review]:
        rows = self._session.scalars(
            select(ReviewRow)
            .where(ReviewRow.program_id == program_id)
            .order_by(ReviewRow.created_at.desc(), ReviewRow.id.desc())
        )
        return [_to_review(row) for row in rows]

    def delete(self, review_id: int) -> None:
        row = self._session.get(ReviewRow, review_id)
        if row is not None:
            self._session.delete(row)


class SqlTaskRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, task: ComparisonTask) -> None:
        row = TaskRow(
            id=task.id,
            owner_id=task.owner_id,
            title=task.title,
            criteria_json=json.dumps(list(task.criteria), ensure_ascii=False),
            alternatives_json=json.dumps(
                [list(pair) for pair in task.alternatives], ensure_ascii=False
            ),
            criteria_matrix_json=(
                serialization.dump_matrix(task.criteria_matrix) if task.criteria_matrix else None
            ),
            alternative_matrices_json=json.dumps(
                {
                    code: matrix.to_dict()
                    for code, matrix in (task.alternative_matrices or {}).items()
                },
                ensure_ascii=False,
            ),
            result_json=serialization.dump_result(task.result),
            updated_at=datetime.now(UTC),
        )
        self._session.add(row)

    def save(self, task: ComparisonTask) -> None:
        row = self._session.get(TaskRow, task.id)
        if row is None:
            self.add(task)
            return
        row.title = task.title
        row.criteria_json = json.dumps(list(task.criteria), ensure_ascii=False)
        row.alternatives_json = json.dumps(
            [list(pair) for pair in task.alternatives], ensure_ascii=False
        )
        row.criteria_matrix_json = (
            serialization.dump_matrix(task.criteria_matrix) if task.criteria_matrix else None
        )
        row.alternative_matrices_json = json.dumps(
            {code: matrix.to_dict() for code, matrix in (task.alternative_matrices or {}).items()},
            ensure_ascii=False,
        )
        row.result_json = serialization.dump_result(task.result)
        row.updated_at = datetime.now(UTC)

    def get(self, task_id: str) -> ComparisonTask | None:
        row = self._session.get(TaskRow, task_id)
        return _to_task(row) if row else None

    def list_by_owner(self, owner_id: str) -> list[ComparisonTask]:
        rows = self._session.scalars(
            select(TaskRow)
            .where(TaskRow.owner_id == owner_id)
            .order_by(TaskRow.updated_at.desc(), TaskRow.id)
        )
        return [_to_task(row) for row in rows]

    def delete(self, task_id: str) -> None:
        row = self._session.get(TaskRow, task_id)
        if row is not None:
            self._session.delete(row)


class SqlScenarioRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, scenario: Scenario) -> Scenario:
        row = ScenarioRow(
            user_id=scenario.user_id,
            name=scenario.name,
            task_id=scenario.task_id,
            created_at=scenario.created_at,
        )
        self._session.add(row)
        self._session.flush()
        scenario.id = row.id
        return scenario

    def get(self, scenario_id: int) -> Scenario | None:
        row = self._session.get(ScenarioRow, scenario_id)
        return _to_scenario(row) if row else None

    def list_by_user(self, user_id: int) -> list[Scenario]:
        rows = self._session.scalars(
            select(ScenarioRow)
            .where(ScenarioRow.user_id == user_id)
            .order_by(ScenarioRow.created_at.desc(), ScenarioRow.id.desc())
        )
        return [_to_scenario(row) for row in rows]

    def delete(self, scenario_id: int) -> None:
        row = self._session.get(ScenarioRow, scenario_id)
        if row is not None:
            self._session.delete(row)


class SqlSnapshotRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, snapshot: RankingSnapshot) -> RankingSnapshot:
        row = SnapshotRow(
            task_id=snapshot.task_id,
            method=snapshot.method,
            result_json=serialization.dump_result(snapshot.result),
            is_consistent=snapshot.is_consistent,
            created_at=snapshot.created_at,
        )
        self._session.add(row)
        self._session.flush()
        return RankingSnapshot(
            id=row.id,
            task_id=snapshot.task_id,
            method=snapshot.method,
            result=snapshot.result,
            created_at=snapshot.created_at,
        )

    def list_by_task(self, task_id: str, limit: int = 50) -> list[RankingSnapshot]:
        rows = self._session.scalars(
            select(SnapshotRow)
            .where(SnapshotRow.task_id == task_id)
            .order_by(SnapshotRow.created_at.desc(), SnapshotRow.id.desc())
            .limit(limit)
        )
        return [_to_snapshot(row) for row in rows]

    def get(self, snapshot_id: int) -> RankingSnapshot | None:
        row = self._session.get(SnapshotRow, snapshot_id)
        return _to_snapshot(row) if row else None


class SqlEventLogRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, event: DomainEvent) -> None:
        if self.exists(event.event_id):
            return
        payload = _event_payload(event)
        row = EventLogRow(
            event_id=event.event_id,
            event_type=type(event).__name__,
            aggregate_id=str(getattr(event, "task_id", "")),
            occurred_at=event.occurred_at,
            payload_json=json.dumps(payload, ensure_ascii=False, default=str),
            delivered=True,
        )
        self._session.add(row)

    def list_recent(self, limit: int = 50) -> list[dict[str, object]]:
        rows = self._session.scalars(
            select(EventLogRow).order_by(EventLogRow.occurred_at.desc()).limit(limit)
        )
        return [
            {
                "event_id": row.event_id,
                "event_type": row.event_type,
                "aggregate_id": row.aggregate_id,
                "occurred_at": row.occurred_at.isoformat(),
                "payload": json.loads(row.payload_json),
            }
            for row in rows
        ]

    def exists(self, event_id: str) -> bool:
        return self._session.get(EventLogRow, event_id) is not None


# --------------------------------------------------------------------------- #
# Преобразования строк БД в доменные объекты
# --------------------------------------------------------------------------- #


def _to_user(row: UserRow) -> User:
    return User(
        id=row.id,
        username=row.username,
        password_hash=row.password_hash,
        role=row.role,
        display_name=row.display_name,
        created_at=row.created_at,
    )


def _to_criterion(row: CriterionRow) -> Criterion:
    return Criterion(
        id=row.id,
        code=row.code,
        name=row.name,
        description=row.description,
        direction=row.direction,
        active=row.active,
        order=row.sort_order,
    )


def _to_university(row: UniversityRow) -> University:
    return University(
        id=row.id,
        name=row.name,
        city=row.city,
        rating=row.rating,
        website=row.website,
    )


def _to_program(row: ProgramRow) -> MasterProgram:
    return MasterProgram(
        id=row.id,
        university_id=row.university_id,
        title=row.title,
        direction=row.direction,
        description=row.description,
        curriculum=row.curriculum,
        requirements=row.requirements,
        study_form=row.study_form,
        duration_years=row.duration_years,
        tuition_rub=row.tuition_rub,
        city=row.city,
        dormitory=row.dormitory,
        teachers=row.teachers,
        career=row.career,
        url=row.url,
        archived=row.archived,
        created_at=row.created_at,
    )


def _to_review(row: ReviewRow) -> Review:
    return Review(
        id=row.id,
        program_id=row.program_id,
        author=row.author,
        rating=row.rating,
        text=row.text,
        created_at=row.created_at,
    )


def _to_task(row: TaskRow) -> ComparisonTask:
    criteria = tuple(json.loads(row.criteria_json))
    alternatives = tuple((pair[0], pair[1]) for pair in json.loads(row.alternatives_json))
    criteria_matrix = (
        serialization.load_matrix(row.criteria_matrix_json) if row.criteria_matrix_json else None
    )
    alternative_matrices: dict[str, PairwiseMatrix] = {
        code: PairwiseMatrix.from_dict(payload)
        for code, payload in json.loads(row.alternative_matrices_json).items()
    }
    return ComparisonTask(
        id=row.id,
        owner_id=row.owner_id,
        title=row.title,
        criteria=criteria,
        alternatives=alternatives,
        criteria_matrix=criteria_matrix,
        alternative_matrices=alternative_matrices,
        result=serialization.load_result(row.result_json),
    )


def _to_scenario(row: ScenarioRow) -> Scenario:
    return Scenario(
        id=row.id,
        user_id=row.user_id,
        name=row.name,
        task_id=row.task_id,
        created_at=row.created_at,
    )


def _to_snapshot(row: SnapshotRow) -> RankingSnapshot:
    result = serialization.load_result(row.result_json)
    if result is None:  # pragma: no cover - повреждённый снимок
        raise LookupError("Повреждённый снимок расчёта")
    return RankingSnapshot(
        id=row.id,
        task_id=row.task_id,
        method=row.method,
        result=result,
        created_at=row.created_at,
    )


def _event_payload(event: DomainEvent) -> dict[str, object]:
    payload: dict[str, object] = {}
    for item in fields(event):
        if item.name in ("event_id", "occurred_at"):
            continue
        value = getattr(event, item.name)
        if isinstance(value, tuple):
            payload[item.name] = list(value)
        else:
            payload[item.name] = value
    return payload
