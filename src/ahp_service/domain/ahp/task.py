"""Агрегат «Задача выбора» и доменные события контекста AHP."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from ahp_service.domain.ahp.calculator import AhpCalculator, LocalPriority
from ahp_service.domain.ahp.consistency import ConsistencyReport
from ahp_service.domain.ahp.matrix import PairwiseMatrix
from ahp_service.domain.ahp.primitives import PriorityVector
from ahp_service.domain.ahp.result import AlternateScore, RankingResult
from ahp_service.domain.shared.errors import IncompleteTaskError
from ahp_service.domain.shared.events import DomainEvent

# --------------------------------------------------------------------------- #
# Доменные события
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class ComparisonTaskCreated(DomainEvent):
    task_id: str
    title: str


@dataclass(frozen=True)
class CriteriaMatrixChanged(DomainEvent):
    task_id: str
    criteria: tuple[str, ...]
    consistency_ratio: float
    is_consistent: bool


@dataclass(frozen=True)
class AlternativeMatrixChanged(DomainEvent):
    task_id: str
    criterion: str
    alternatives: tuple[str, ...]
    consistency_ratio: float
    is_consistent: bool


@dataclass(frozen=True)
class ConsistencyViolated(DomainEvent):
    task_id: str
    matrix_kind: str  # "criteria" | "alternative"
    criterion: str | None
    consistency_ratio: float


@dataclass(frozen=True)
class RankingCalculated(DomainEvent):
    task_id: str
    method: str
    winner_id: str | None
    winner_name: str | None
    winner_score: float | None
    is_consistent: bool


@dataclass(frozen=True)
class CriteriaMatrixReset(DomainEvent):
    task_id: str
    criterion: str


@dataclass(frozen=True)
class CriterionAdded(DomainEvent):
    task_id: str
    criterion: str


@dataclass(frozen=True)
class CriterionRemoved(DomainEvent):
    task_id: str
    criterion: str


@dataclass(frozen=True)
class AlternativeAdded(DomainEvent):
    task_id: str
    alternative_id: str
    alternative_name: str


@dataclass(frozen=True)
class AlternativeRemoved(DomainEvent):
    task_id: str
    alternative_id: str


@dataclass(frozen=True)
class AlternativeMatrixReset(DomainEvent):
    task_id: str
    criterion: str


# --------------------------------------------------------------------------- #
# Агрегат
# --------------------------------------------------------------------------- #


@dataclass
class ComparisonTask:
    """Агрегат задачи выбора программы магистратуры методом AHP.

    Корень агрегата хранит упорядоченные критерии и альтернативы, матрицы
    попарных сравнений и последний результат расчёта. Все изменения
    выполняются методами агрегата, которые поддерживают инварианты и
    накапливают доменные события.
    """

    id: str
    owner_id: str
    title: str
    criteria: tuple[str, ...]
    alternatives: tuple[tuple[str, str], ...]  # (id, name)
    criteria_matrix: PairwiseMatrix | None = None
    alternative_matrices: dict[str, PairwiseMatrix] | None = None
    result: RankingResult | None = None
    _events: list[DomainEvent] | None = None

    def __post_init__(self) -> None:
        if not self.id:
            raise IncompleteTaskError("Идентификатор задачи обязателен")
        if not self.criteria:
            raise IncompleteTaskError("Задача должна содержать хотя бы один критерий")
        if not self.alternatives:
            raise IncompleteTaskError("Задача должна содержать хотя бы одну альтернативу")
        if len(set(self.criteria)) != len(self.criteria):
            raise IncompleteTaskError("Коды критериев должны быть уникальны")
        alt_ids = [alt_id for alt_id, _ in self.alternatives]
        if len(set(alt_ids)) != len(alt_ids):
            raise IncompleteTaskError("Идентификаторы альтернатив должны быть уникальны")
        # После инициализации словарь матриц всегда непустой (по матрице на критерий).
        matrices: dict[str, PairwiseMatrix] = dict(self.alternative_matrices or {})
        self._events = self._events or []
        if self.criteria_matrix is None:
            self.criteria_matrix = PairwiseMatrix.identity(self.criteria)
        else:
            self._check_criteria_matrix(self.criteria_matrix)
        alt_labels = tuple(alt_ids)
        for code in self.criteria:
            if code not in matrices:
                matrices[code] = PairwiseMatrix.identity(alt_labels)
        for code, matrix in matrices.items():
            self._check_alternative_matrix(code, matrix)
        self.alternative_matrices = matrices

    @property
    def matrices(self) -> dict[str, PairwiseMatrix]:
        """Матрицы альтернатив по критериям (гарантированно определены)."""
        if self.alternative_matrices is None:  # pragma: no cover - защита типа
            self.alternative_matrices = {}
        return self.alternative_matrices

    # ------------------------------------------------------------------ #
    # События
    # ------------------------------------------------------------------ #
    @property
    def events(self) -> tuple[DomainEvent, ...]:
        return tuple(self._events or ())

    def pull_events(self) -> tuple[DomainEvent, ...]:
        events = tuple(self._events or ())
        self._events = []
        return events

    def _record(self, event: DomainEvent) -> None:
        assert self._events is not None
        self._events.append(event)

    # ------------------------------------------------------------------ #
    # Фабрика
    # ------------------------------------------------------------------ #
    @classmethod
    def create(
        cls,
        task_id: str,
        owner_id: str,
        title: str,
        criteria: tuple[str, ...],
        alternatives: tuple[tuple[str, str], ...],
    ) -> ComparisonTask:
        task = cls(
            id=task_id,
            owner_id=owner_id,
            title=title.strip() or "Новая задача выбора",
            criteria=tuple(criteria),
            alternatives=tuple(alternatives),
        )
        task._record(ComparisonTaskCreated(task_id=task.id, title=task.title))
        return task

    # ------------------------------------------------------------------ #
    # Инварианты матриц
    # ------------------------------------------------------------------ #
    def _check_criteria_matrix(self, matrix: PairwiseMatrix) -> None:
        if matrix.labels != self.criteria:
            raise IncompleteTaskError("Метки матрицы критериев не совпадают с критериями задачи")

    def _check_alternative_matrix(self, criterion: str, matrix: PairwiseMatrix) -> None:
        if criterion not in self.criteria:
            raise IncompleteTaskError(f"Критерий {criterion!r} отсутствует в задаче")
        expected = tuple(alt_id for alt_id, _ in self.alternatives)
        if matrix.labels != expected:
            raise IncompleteTaskError(
                f"Метки матрицы альтернатив по критерию {criterion!r} "
                "не совпадают с альтернативами задачи"
            )

    # ------------------------------------------------------------------ #
    # Критерии и альтернативы
    # ------------------------------------------------------------------ #
    def add_criterion(self, code: str) -> None:
        if code in self.criteria:
            raise IncompleteTaskError(f"Критерий {code!r} уже есть в задаче")
        self.criteria = (*self.criteria, code)
        if self.criteria_matrix is not None:
            self.criteria_matrix = self.criteria_matrix.with_label(code)
        alt_ids = tuple(alt_id for alt_id, _ in self.alternatives)
        self.matrices[code] = PairwiseMatrix.identity(alt_ids)
        self.result = None
        self._record(CriterionAdded(task_id=self.id, criterion=code))

    def remove_criterion(self, code: str) -> None:
        if code not in self.criteria:
            raise IncompleteTaskError(f"Критерий {code!r} отсутствует в задаче")
        if len(self.criteria) <= 1:
            raise IncompleteTaskError("В задаче должен остаться хотя бы один критерий")
        self.criteria = tuple(item for item in self.criteria if item != code)
        self.matrices.pop(code, None)
        if self.criteria_matrix is not None and code in self.criteria_matrix.labels:
            self.criteria_matrix = self.criteria_matrix.without_label(code)
        self.result = None
        self._record(CriterionRemoved(task_id=self.id, criterion=code))

    def add_alternative(self, alternative_id: str, name: str) -> None:
        if any(alt_id == alternative_id for alt_id, _ in self.alternatives):
            raise IncompleteTaskError(f"Альтернатива {alternative_id!r} уже есть в задаче")
        self.alternatives = (*self.alternatives, (alternative_id, name))
        if self.matrices:
            for code in list(self.matrices):
                self.matrices[code] = self.matrices[code].with_label(alternative_id)
        self.result = None
        self._record(
            AlternativeAdded(task_id=self.id, alternative_id=alternative_id, alternative_name=name)
        )

    def remove_alternative(self, alternative_id: str) -> None:
        if all(alt_id != alternative_id for alt_id, _ in self.alternatives):
            raise IncompleteTaskError(f"Альтернатива {alternative_id!r} отсутствует в задаче")
        if len(self.alternatives) <= 1:
            raise IncompleteTaskError("В задаче должна остаться хотя бы одна альтернатива")
        self.alternatives = tuple(
            (alt_id, name) for alt_id, name in self.alternatives if alt_id != alternative_id
        )
        if self.matrices:
            for code in list(self.matrices):
                matrix = self.matrices[code]
                if alternative_id in matrix.labels:
                    self.matrices[code] = matrix.without_label(alternative_id)
        self.result = None
        self._record(AlternativeRemoved(task_id=self.id, alternative_id=alternative_id))

    # ------------------------------------------------------------------ #
    # Матрицы попарных сравнений
    # ------------------------------------------------------------------ #
    def ensure_criteria_matrix(self) -> PairwiseMatrix:
        if self.criteria_matrix is None:
            self.criteria_matrix = PairwiseMatrix.identity(self.criteria)
        return self.criteria_matrix

    def ensure_alternative_matrix(self, criterion: str) -> PairwiseMatrix:
        if criterion not in self.criteria:
            raise IncompleteTaskError(f"Критерий {criterion!r} отсутствует в задаче")
        if criterion not in self.matrices:
            self.matrices[criterion] = PairwiseMatrix.identity(
                tuple(alt_id for alt_id, _ in self.alternatives)
            )
        return self.matrices[criterion]

    def set_criteria_judgement(self, i: int, j: int, value: Fraction | int | str) -> None:
        """Задать суждение ``a[i][j]`` в матрице критериев."""
        matrix = self.criteria_matrix or PairwiseMatrix.identity(self.criteria)
        updated = matrix.judge(i, j, value)
        self.criteria_matrix = updated
        self.result = None
        report = AhpCalculator.consistency(updated)
        self._record(
            CriteriaMatrixChanged(
                task_id=self.id,
                criteria=self.criteria,
                consistency_ratio=report.consistency_ratio,
                is_consistent=report.is_consistent,
            )
        )
        if not report.is_consistent:
            self._record(
                ConsistencyViolated(
                    task_id=self.id,
                    matrix_kind="criteria",
                    criterion=None,
                    consistency_ratio=report.consistency_ratio,
                )
            )

    def reset_criteria_judgement(self, i: int, j: int) -> None:
        if self.criteria_matrix is None:
            return
        self.criteria_matrix = self.criteria_matrix.reset(i, j)
        self.result = None

    def set_alternative_judgement(
        self, criterion: str, i: int, j: int, value: Fraction | int | str
    ) -> None:
        """Задать суждение ``a[i][j]`` в матрице альтернатив по критерию."""
        matrix = self.ensure_alternative_matrix(criterion)
        updated = matrix.judge(i, j, value)
        self.matrices[criterion] = updated
        self.result = None
        report = AhpCalculator.consistency(updated)
        alt_ids = tuple(alt_id for alt_id, _ in self.alternatives)
        self._record(
            AlternativeMatrixChanged(
                task_id=self.id,
                criterion=criterion,
                alternatives=alt_ids,
                consistency_ratio=report.consistency_ratio,
                is_consistent=report.is_consistent,
            )
        )
        if not report.is_consistent:
            self._record(
                ConsistencyViolated(
                    task_id=self.id,
                    matrix_kind="alternative",
                    criterion=criterion,
                    consistency_ratio=report.consistency_ratio,
                )
            )

    def reset_alternative_judgement(self, criterion: str, i: int, j: int) -> None:
        matrix = self.ensure_alternative_matrix(criterion)
        self.matrices[criterion] = matrix.reset(i, j)
        self.result = None

    # ------------------------------------------------------------------ #
    # Расчёт
    # ------------------------------------------------------------------ #
    def calculate(self, method: str = "normalize") -> RankingResult:
        """Выполнить расчёт AHP и сохранить рейтинг в агрегате."""
        criteria_matrix = self.criteria_matrix
        if criteria_matrix is None:
            raise IncompleteTaskError("Матрица критериев ещё не задана")
        missing = [code for code in self.criteria if code not in self.matrices]
        if missing:
            raise IncompleteTaskError(
                "Не заданы матрицы альтернатив по критериям: " + ", ".join(missing)
            )

        criteria_eval = AhpCalculator.evaluate(criteria_matrix, method)
        local: dict[str, LocalPriority] = {}
        local_priorities: list[tuple[str, PriorityVector]] = []
        local_consistency: list[tuple[str, ConsistencyReport]] = []
        for code in self.criteria:
            report = AhpCalculator.evaluate(self.matrices[code], method)
            local[code] = report
            local_priorities.append((code, report.vector))
            local_consistency.append((code, report.consistency))

        aggregated, all_consistent = AhpCalculator.aggregate(
            self.alternatives,
            criteria_eval.vector,
            local,
        )

        ordered = sorted(aggregated, key=lambda item: item[2], reverse=True)
        rank_by_id: dict[str, int] = {}
        previous_score: float | None = None
        current_rank = 0
        for position, (alt_id, _, score, _) in enumerate(ordered, start=1):
            if previous_score is None or abs(score - previous_score) > 1e-12:
                current_rank = position
                previous_score = score
            rank_by_id[alt_id] = current_rank

        scores = tuple(
            AlternateScore(
                alternative_id=alt_id,
                alternative_name=name,
                score=score,
                rank=rank_by_id[alt_id],
                contributions=tuple(contributions.items()),
            )
            for alt_id, name, score, contributions in aggregated
        )

        result = RankingResult(
            method=method,
            criteria_weights=criteria_eval.vector,
            criteria_consistency=criteria_eval.consistency,
            local_priorities=tuple(local_priorities),
            local_consistency=tuple(local_consistency),
            scores=scores,
            is_consistent=criteria_eval.consistency.is_consistent and all_consistent,
        )
        self.result = result

        winner = result.ranked()[0] if result.scores else None
        self._record(
            RankingCalculated(
                task_id=self.id,
                method=method,
                winner_id=winner.alternative_id if winner else None,
                winner_name=winner.alternative_name if winner else None,
                winner_score=winner.score if winner else None,
                is_consistent=result.is_consistent,
            )
        )
        return result
