"""Доменный сервис расчёта приоритетов и согласованности AHP."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from math import fsum, prod

from ahp_service.domain.ahp.consistency import ConsistencyReport
from ahp_service.domain.ahp.matrix import PairwiseMatrix
from ahp_service.domain.ahp.primitives import PriorityVector
from ahp_service.domain.shared.errors import ConvergenceError

DEFAULT_EPSILON = 1e-12
DEFAULT_MAX_ITERATIONS = 1000
SUPPORTED_METHODS = ("normalize", "eigenvector", "geometric")


@dataclass(frozen=True)
class LocalPriority:
    """Локальный вектор приоритетов и отчёт о согласованности матрицы."""

    vector: PriorityVector
    consistency: ConsistencyReport


class AhpCalculator:
    """Доменный сервис метода анализа иерархий.

    Методы:
    - ``normalize`` — нормировка столбцов и усреднение строк (метод лекции);
    - ``eigenvector`` — главный собственный вектор (степенной метод Саати);
    - ``geometric`` — метод геометрического среднего (Кроуфорд–Уильямс).
    """

    @staticmethod
    def priority_vector(matrix: PairwiseMatrix, method: str = "normalize") -> PriorityVector:
        if method == "normalize":
            return AhpCalculator.normalize(matrix)
        if method == "eigenvector":
            return AhpCalculator.eigenvector(matrix).vector
        if method == "geometric":
            return AhpCalculator.geometric(matrix)
        raise ValueError(f"Неизвестный метод расчёта приоритетов: {method!r}")

    @staticmethod
    def normalize(matrix: PairwiseMatrix) -> PriorityVector:
        """Нормировка каждого столбца и усреднение строк (метод лекции)."""
        size = matrix.size
        rows = matrix.rows()
        column_sums = [sum((rows[i][j] for i in range(size)), Fraction(0)) for j in range(size)]
        normalized = [[rows[i][j] / column_sums[j] for j in range(size)] for i in range(size)]
        weights = [sum(normalized[i], Fraction(0)) / size for i in range(size)]
        return PriorityVector(
            labels=matrix.labels,
            weights=PriorityVector.normalize_fractions(weights),
        )

    @staticmethod
    def geometric(matrix: PairwiseMatrix) -> PriorityVector:
        """Вектор приоритетов как нормированное геометрическое среднее строк."""
        size = matrix.size
        rows = matrix.rows()
        means = [prod(float(value) for value in row) ** (1.0 / size) for row in rows]
        total = fsum(means)
        if total <= 0:
            raise ConvergenceError("Геометрическое среднее строк не положительно")
        return PriorityVector(
            labels=matrix.labels,
            weights=tuple(mean / total for mean in means),
        )

    @staticmethod
    def eigenvector(
        matrix: PairwiseMatrix,
        epsilon: float = DEFAULT_EPSILON,
        max_iterations: int = DEFAULT_MAX_ITERATIONS,
    ) -> LocalPriority:
        """Главный собственный вектор и наибольшее собственное значение.

        Степенной метод: начиная с равномерного вектора, многократно
        умножаем на матрицу и нормируем; сходимость контролируется по
        максимальному изменению компонент. Для согласованной матрицы
        ``lambda_max = n``.
        """
        size = matrix.size
        rows = matrix.rows()
        vector = [1.0 / size] * size
        for _ in range(max_iterations):
            product = [
                fsum(float(rows[i][j]) * vector[j] for j in range(size)) for i in range(size)
            ]
            total = fsum(product)
            if total <= 0:
                raise ConvergenceError("Степенной метод получил нулевой вектор")
            updated = [value / total for value in product]
            delta = max(abs(updated[i] - vector[i]) for i in range(size))
            vector = updated
            if delta < epsilon:
                break
        else:
            raise ConvergenceError(f"Степенной метод не сошёлся за {max_iterations} итераций")

        lambda_max = AhpCalculator.rayleigh_quotient(matrix, vector)
        consistency = ConsistencyReport.from_eigenvalue(size, lambda_max)
        return LocalPriority(
            vector=PriorityVector(labels=matrix.labels, weights=tuple(vector)),
            consistency=consistency,
        )

    @staticmethod
    def rayleigh_quotient(matrix: PairwiseMatrix, vector: list[float] | tuple[float, ...]) -> float:
        """Отношение Рэлея ``w^T A w / w^T w`` — оценка собственного значения."""
        rows = matrix.rows()
        size = matrix.size
        numerator = fsum(
            float(rows[i][j]) * vector[i] * vector[j] for i in range(size) for j in range(size)
        )
        denominator = fsum(value * value for value in vector)
        if denominator == 0:
            raise ConvergenceError("Нулевой вектор не может быть собственным")
        return numerator / denominator

    @staticmethod
    def consistency(matrix: PairwiseMatrix) -> ConsistencyReport:
        """Отчёт о согласованности матрицы (через степенной метод)."""
        return AhpCalculator.eigenvector(matrix).consistency

    @staticmethod
    def evaluate(matrix: PairwiseMatrix, method: str = "normalize") -> LocalPriority:
        """Вектор приоритетов выбранным методом и отчёт о согласованности."""
        if method not in SUPPORTED_METHODS:
            raise ValueError(f"Неизвестный метод расчёта приоритетов: {method!r}")
        if method == "eigenvector":
            return AhpCalculator.eigenvector(matrix)
        vector = AhpCalculator.priority_vector(matrix, method)
        # Согласованность всегда определяется через lambda_max.
        consistency = AhpCalculator.consistency(matrix)
        return LocalPriority(vector=vector, consistency=consistency)

    @staticmethod
    def aggregate(
        alternatives: tuple[tuple[str, str], ...],
        weights: PriorityVector,
        local: Mapping[str, LocalPriority],
    ) -> tuple[list[tuple[str, str, float, dict[str, float]]], bool]:
        """Свёртка локальных приоритетов: ``g = V w``.

        ``alternatives`` — пары ``(id, name)`` в порядке альтернатив;
        ``local`` — словарь «код критерия → локальный вектор по альтернативам».
        Возвращает список ``(id, name, score, contributions)`` в порядке
        переданных альтернатив и признак согласованности всех матриц.
        """
        contributions: list[dict[str, float]] = [{} for _ in alternatives]
        scores: list[float] = [0.0 for _ in alternatives]
        consistent = True
        for criterion_index, criterion in enumerate(weights.labels):
            entry = local.get(criterion)
            if entry is None:
                raise KeyError(f"Отсутствует матрица альтернатив по критерию {criterion!r}")
            if not entry.consistency.is_consistent:
                consistent = False
            for alt_index, (alt_id, _) in enumerate(alternatives):
                local_weight = entry.vector.weight(alt_id)
                contribution = weights.weights[criterion_index] * local_weight
                contributions[alt_index][criterion] = contribution
                scores[alt_index] += contribution
        result = [
            (alt_id, name, scores[index], contributions[index])
            for index, (alt_id, name) in enumerate(alternatives)
        ]
        return result, consistent
