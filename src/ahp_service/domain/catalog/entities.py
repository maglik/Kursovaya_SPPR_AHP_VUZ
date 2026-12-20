"""Контекст Catalog: вузы, программы магистратуры, критерии, отзывы."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass
class Criterion:
    """Критерий выбора программы магистратуры."""

    code: str
    name: str
    description: str = ""
    direction: str = "maximize"  # maximize | minimize
    active: bool = True
    order: int = 0
    id: int | None = None

    def rename(self, name: str, description: str = "") -> None:
        self.name = name.strip()
        self.description = description.strip()


@dataclass
class University:
    """Вуз."""

    name: str
    city: str
    rating: float = 0.0
    website: str = ""
    id: int | None = None


@dataclass
class MasterProgram:
    """Программа магистратуры — альтернатива выбора."""

    university_id: int
    title: str
    direction: str = ""
    description: str = ""
    curriculum: str = ""
    requirements: str = ""
    study_form: str = "очная"
    duration_years: float = 2.0
    tuition_rub: int = 0
    city: str = ""
    dormitory: bool = False
    teachers: str = ""
    career: str = ""
    url: str = ""
    archived: bool = False
    id: int | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def update(self, **changes: object) -> None:
        allowed = {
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
        }
        for key, value in changes.items():
            if key not in allowed:
                raise AttributeError(f"Поле {key!r} нельзя изменить")
            setattr(self, key, value)

    def archive(self) -> None:
        self.archived = True


@dataclass
class Review:
    """Отзыв студента или выпускника о программе."""

    program_id: int
    author: str
    rating: int
    text: str = ""
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    id: int | None = None

    def __post_init__(self) -> None:
        if not 1 <= self.rating <= 5:
            raise ValueError("Оценка отзыва должна быть от 1 до 5")
