"""Доменные исключения."""

from __future__ import annotations


class DomainError(Exception):
    """Базовое исключение предметной области."""


class InvalidMatrixError(DomainError):
    """Матрица попарных сравнений нарушает инварианты AHP."""


class IncompleteTaskError(DomainError):
    """Задача выбора не содержит всех данных, необходимых для расчёта."""


class UnknownCriterionError(DomainError):
    """Обращение к критерию, отсутствующему в задаче выбора."""


class ConvergenceError(DomainError):
    """Итерационный метод не сошёлся к главному собственному вектору."""
