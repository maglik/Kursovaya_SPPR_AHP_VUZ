"""Вектор приоритетов — объект-значение AHP."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import fsum

from ahp_service.domain.shared.errors import InvalidMatrixError


@dataclass(frozen=True)
class PriorityVector:
    """Нормированный вектор приоритетов: элементы неотрицательны, сумма = 1."""

    labels: tuple[str, ...]
    weights: tuple[float, ...]

    def __post_init__(self) -> None:
        if len(self.labels) != len(self.weights):
            raise InvalidMatrixError("Число меток не совпадает с числом весов")
        if not self.labels:
            raise InvalidMatrixError("Вектор приоритетов не может быть пустым")
        if any(weight < 0 for weight in self.weights):
            raise InvalidMatrixError("Веса приоритетов не могут быть отрицательными")
        total = fsum(self.weights)
        if abs(total - 1.0) > 1e-9 and total > 0:
            raise InvalidMatrixError(f"Сумма весов должна равняться 1, получено {total}")

    @classmethod
    def from_values(cls, labels: tuple[str, ...], values: tuple[float, ...]) -> PriorityVector:
        total = fsum(values)
        if total <= 0:
            raise InvalidMatrixError("Сумма значений приоритетов должна быть положительной")
        return cls(labels=labels, weights=tuple(value / total for value in values))

    def weight(self, label: str) -> float:
        try:
            return self.weights[self.labels.index(label)]
        except ValueError as exc:
            raise InvalidMatrixError(f"Метка {label!r} отсутствует в векторе приоритетов") from exc

    def __getitem__(self, index: int) -> float:
        return self.weights[index]

    def __len__(self) -> int:
        return len(self.weights)

    def as_dict(self) -> dict[str, float]:
        return dict(zip(self.labels, self.weights, strict=True))

    def rounded(self, digits: int = 4) -> tuple[float, ...]:
        return tuple(round(weight, digits) for weight in self.weights)

    @staticmethod
    def normalize_fractions(values: list[Fraction]) -> tuple[float, ...]:
        """Нормировать точные рациональные значения и вернуть числа с плавающей точкой."""
        total = sum(values, Fraction(0))
        if total <= 0:
            raise InvalidMatrixError("Сумма значений приоритетов должна быть положительной")
        return tuple(float(value / total) for value in values)
