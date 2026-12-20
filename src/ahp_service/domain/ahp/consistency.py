"""Проверка согласованности матрицы попарных сравнений."""

from __future__ import annotations

from dataclasses import dataclass

# Случайные индексы Саати (Random Index) для матриц порядка 1..10.
RANDOM_INDEX: dict[int, float] = {
    1: 0.0,
    2: 0.0,
    3: 0.58,
    4: 0.90,
    5: 1.12,
    6: 1.24,
    7: 1.32,
    8: 1.41,
    9: 1.45,
    10: 1.49,
}

CONSISTENCY_THRESHOLD = 0.1


@dataclass(frozen=True)
class ConsistencyReport:
    """Результат проверки согласованности матрицы.

    ``lambda_max`` — наибольшее собственное значение,
    ``consistency_index`` — индекс согласованности (ИС),
    ``consistency_ratio`` — отношение согласованности (ОС).
    """

    order: int
    lambda_max: float
    consistency_index: float
    consistency_ratio: float
    random_index: float
    is_consistent: bool

    @classmethod
    def from_eigenvalue(cls, order: int, lambda_max: float) -> ConsistencyReport:
        if order < 1:
            raise ValueError("Порядок матрицы должен быть положительным")
        ci = 0.0 if order == 1 else max(0.0, (lambda_max - order) / (order - 1))
        ri = RANDOM_INDEX.get(order, 1.49)
        cr = 0.0 if ri == 0.0 else ci / ri
        return cls(
            order=order,
            lambda_max=lambda_max,
            consistency_index=ci,
            consistency_ratio=cr,
            random_index=ri,
            is_consistent=cr <= CONSISTENCY_THRESHOLD,
        )

    def as_dict(self) -> dict[str, float | int | bool]:
        return {
            "order": self.order,
            "lambda_max": self.lambda_max,
            "consistency_index": self.consistency_index,
            "consistency_ratio": self.consistency_ratio,
            "random_index": self.random_index,
            "is_consistent": self.is_consistent,
        }
