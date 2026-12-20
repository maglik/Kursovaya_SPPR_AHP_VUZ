"""Контекст Identity: пользователи и профиль абитуриента."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime


class Roles:
    APPLICANT = "applicant"
    ADMIN = "admin"

    ALL = (APPLICANT, ADMIN)


@dataclass
class User:
    """Учётная запись."""

    username: str
    password_hash: str
    role: str = Roles.APPLICANT
    display_name: str = ""
    id: int | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        self.username = self.username.strip()
        if not self.username:
            raise ValueError("Имя пользователя обязательно")
        if self.role not in Roles.ALL:
            raise ValueError(f"Неизвестная роль: {self.role!r}")

    @property
    def is_admin(self) -> bool:
        return self.role == Roles.ADMIN


@dataclass
class ApplicantProfile:
    """Профиль абитуриента."""

    user_id: int
    education: str = ""
    preferred_directions: str = ""
    preferred_city: str = ""
    budget_rub: int = 0
    study_form: str = "любая"
    priority_criteria: str = ""
    id: int | None = None

    def update(
        self,
        *,
        education: str,
        preferred_directions: str,
        preferred_city: str,
        budget_rub: int,
        study_form: str,
        priority_criteria: str,
    ) -> None:
        if budget_rub < 0:
            raise ValueError("Бюджет не может быть отрицательным")
        self.education = education.strip()
        self.preferred_directions = preferred_directions.strip()
        self.preferred_city = preferred_city.strip()
        self.budget_rub = budget_rub
        self.study_form = study_form.strip() or "любая"
        self.priority_criteria = priority_criteria.strip()
