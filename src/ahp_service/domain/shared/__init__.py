"""Общие доменные примитивы."""

from ahp_service.domain.shared.errors import (
    ConvergenceError,
    DomainError,
    IncompleteTaskError,
    InvalidMatrixError,
    UnknownCriterionError,
)
from ahp_service.domain.shared.events import DomainEvent

__all__ = [
    "ConvergenceError",
    "DomainError",
    "DomainEvent",
    "IncompleteTaskError",
    "InvalidMatrixError",
    "UnknownCriterionError",
]
