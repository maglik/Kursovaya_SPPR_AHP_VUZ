"""Доменный контекст AHP: матрицы, приоритеты, согласованность, задача выбора."""

from ahp_service.domain.ahp.calculator import AhpCalculator, LocalPriority
from ahp_service.domain.ahp.consistency import RANDOM_INDEX, ConsistencyReport
from ahp_service.domain.ahp.matrix import PairwiseMatrix
from ahp_service.domain.ahp.primitives import PriorityVector
from ahp_service.domain.ahp.result import AlternateScore, RankingResult
from ahp_service.domain.ahp.saaty import SAATY_VALUES, format_saaty, parse_saaty
from ahp_service.domain.ahp.snapshot import RankingSnapshot, RankingSnapshotSaved
from ahp_service.domain.ahp.task import (
    AlternativeAdded,
    AlternativeMatrixChanged,
    AlternativeMatrixReset,
    AlternativeRemoved,
    ComparisonTask,
    ComparisonTaskCreated,
    ConsistencyViolated,
    CriteriaMatrixChanged,
    CriteriaMatrixReset,
    CriterionAdded,
    CriterionRemoved,
    RankingCalculated,
)

__all__ = [
    "RANDOM_INDEX",
    "SAATY_VALUES",
    "AhpCalculator",
    "AlternateScore",
    "AlternativeAdded",
    "AlternativeMatrixChanged",
    "AlternativeMatrixReset",
    "AlternativeRemoved",
    "ComparisonTask",
    "ComparisonTaskCreated",
    "ConsistencyReport",
    "ConsistencyViolated",
    "CriteriaMatrixChanged",
    "CriteriaMatrixReset",
    "CriterionAdded",
    "CriterionRemoved",
    "LocalPriority",
    "PairwiseMatrix",
    "PriorityVector",
    "RankingCalculated",
    "RankingResult",
    "RankingSnapshot",
    "RankingSnapshotSaved",
    "format_saaty",
    "parse_saaty",
]
