"""DTO снимков расчёта и представлений для слоя представления."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class TaskSummary:
    id: str
    title: str
    criteria_count: int
    alternatives_count: int
    has_result: bool
    winner_name: str | None = None


@dataclass(frozen=True)
class RankingRow:
    alternative_id: str
    alternative_name: str
    score: float
    rank: int
    contributions: dict[str, float]


@dataclass(frozen=True)
class ConsistencyView:
    lambda_max: float
    consistency_index: float
    consistency_ratio: float
    is_consistent: bool


@dataclass(frozen=True)
class RankingView:
    method: str
    is_consistent: bool
    criteria_weights: dict[str, float]
    criteria_consistency: ConsistencyView
    local_consistency: dict[str, ConsistencyView]
    local_weights: dict[str, dict[str, float]]
    rows: list[RankingRow] = field(default_factory=list)


@dataclass(frozen=True)
class ProgramView:
    id: int
    university_id: int
    university_name: str
    title: str
    direction: str
    city: str
    tuition_rub: int
    study_form: str
    duration_years: float
    dormitory: bool
    rating: float
    reviews_count: int


@dataclass(frozen=True)
class ProgramDetail:
    id: int
    university_id: int
    university_name: str
    title: str
    direction: str
    description: str
    curriculum: str
    requirements: str
    study_form: str
    duration_years: float
    tuition_rub: int
    city: str
    dormitory: bool
    teachers: str
    career: str
    url: str
    rating: float
    reviews: list[dict[str, object]]
