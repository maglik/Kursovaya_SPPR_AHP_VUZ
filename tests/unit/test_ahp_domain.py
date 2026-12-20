"""Юнит-тесты доменного ядра AHP."""

from __future__ import annotations

from fractions import Fraction

import pytest

from ahp_service.domain.ahp.calculator import AhpCalculator
from ahp_service.domain.ahp.consistency import ConsistencyReport
from ahp_service.domain.ahp.matrix import PairwiseMatrix
from ahp_service.domain.ahp.primitives import PriorityVector
from ahp_service.domain.ahp.saaty import format_saaty, parse_saaty
from ahp_service.domain.ahp.task import (
    AlternativeMatrixChanged,
    ComparisonTask,
    ConsistencyViolated,
    CriteriaMatrixChanged,
    RankingCalculated,
)
from ahp_service.domain.shared.errors import (
    IncompleteTaskError,
    InvalidMatrixError,
)

# Лекционный пример: выбор квартиры (5 критериев).
LECTURE_LABELS = ("price", "size", "rooms", "proximity", "category")
LECTURE_ROWS = [
    ["1", "3", "1", "1/2", "5"],
    ["1/3", "1", "1/4", "1/7", "2"],
    ["1", "4", "1", "1", "6"],
    ["2", "7", "1", "1", "8"],
    ["1/5", "1/2", "1/6", "1/8", "1"],
]
LECTURE_WEIGHTS = (0.224, 0.071, 0.282, 0.384, 0.039)

# Пример из Papathanasiou & Ploskas (гл. 5): 4 критерия.
PAP_LABELS = ("investment", "employment", "social", "environmental")
PAP_ROWS = [
    ["1", "1", "5", "3"],
    ["1", "1", "5", "3"],
    ["1/5", "1/5", "1", "1/3"],
    ["1/3", "1/3", "3", "1"],
]
PAP_WEIGHTS = (0.390, 0.390, 0.068, 0.152)


class TestSaaty:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("1", Fraction(1)),
            ("9", Fraction(9)),
            ("1/3", Fraction(1, 3)),
            ("0.5", Fraction(1, 2)),
            (" 4 ", Fraction(4)),
        ],
    )
    def test_parse_valid(self, text: str, expected: Fraction) -> None:
        assert parse_saaty(text) == expected

    @pytest.mark.parametrize("text", ["", "0", "10", "2/3", "abc", "1/0", "1,5"])
    def test_parse_invalid(self, text: str) -> None:
        with pytest.raises(InvalidMatrixError):
            parse_saaty(text)

    def test_format(self) -> None:
        assert format_saaty(Fraction(3)) == "3"
        assert format_saaty(Fraction(1, 3)) == "1/3"


class TestPairwiseMatrix:
    def test_identity(self) -> None:
        matrix = PairwiseMatrix.identity(("a", "b", "c"))
        assert matrix.size == 3
        assert matrix.value(0, 1) == 1
        assert matrix.rows() == (
            (Fraction(1), Fraction(1), Fraction(1)),
            (Fraction(1), Fraction(1), Fraction(1)),
            (Fraction(1), Fraction(1), Fraction(1)),
        )

    def test_from_rows_reciprocity(self) -> None:
        matrix = PairwiseMatrix.from_rows(("a", "b"), [["1", "3"], ["1/3", "1"]])
        assert matrix.value(0, 1) == 3
        assert matrix.value(1, 0) == Fraction(1, 3)

    def test_from_rows_rejects_non_reciprocal(self) -> None:
        with pytest.raises(InvalidMatrixError, match="обратносимметричн"):
            PairwiseMatrix.from_rows(("a", "b"), [["1", "3"], ["1/2", "1"]])

    def test_from_rows_rejects_bad_diagonal(self) -> None:
        with pytest.raises(InvalidMatrixError, match="диагонал"):
            PairwiseMatrix.from_rows(("a", "b"), [["2", "1"], ["1", "1"]])

    def test_from_rows_rejects_off_scale(self) -> None:
        with pytest.raises(InvalidMatrixError):
            PairwiseMatrix.from_rows(("a", "b"), [["1", "11"], ["1/11", "1"]])

    def test_from_rows_rejects_ragged(self) -> None:
        with pytest.raises(InvalidMatrixError, match="длину"):
            PairwiseMatrix.from_rows(("a", "b"), [["1", "1"], ["1"]])

    def test_duplicate_labels_rejected(self) -> None:
        with pytest.raises(InvalidMatrixError, match="уникальн"):
            PairwiseMatrix.identity(("a", "a"))

    def test_judge_sets_reverse_element(self) -> None:
        matrix = PairwiseMatrix.identity(("a", "b", "c"))
        updated = matrix.judge(0, 1, 5)
        assert updated.value(0, 1) == 5
        assert updated.value(1, 0) == Fraction(1, 5)
        assert updated.is_judged(0, 1)
        assert not updated.is_judged(0, 2)

    def test_judge_from_lower_triangle(self) -> None:
        matrix = PairwiseMatrix.identity(("a", "b", "c"))
        updated = matrix.judge(1, 0, "1/5")
        assert updated.value(1, 0) == Fraction(1, 5)
        assert updated.value(0, 1) == 5

    def test_judge_rejects_diagonal(self) -> None:
        matrix = PairwiseMatrix.identity(("a", "b"))
        with pytest.raises(InvalidMatrixError):
            matrix.judge(0, 0, 2)

    def test_judge_rejects_bad_value(self) -> None:
        matrix = PairwiseMatrix.identity(("a", "b"))
        with pytest.raises(InvalidMatrixError):
            matrix.judge(0, 1, 10)
        with pytest.raises(InvalidMatrixError):
            matrix.judge(0, 1, Fraction(2, 3))

    def test_reset(self) -> None:
        matrix = PairwiseMatrix.identity(("a", "b")).judge(0, 1, 7).reset(0, 1)
        assert matrix.value(0, 1) == 1
        assert not matrix.is_judged(0, 1)
        # Сброшенная пара остаётся в матрице и участвует в расчёте как 1.

    def test_without_label(self) -> None:
        matrix = PairwiseMatrix.from_rows(
            ("a", "b", "c"),
            [["1", "3", "5"], ["1/3", "1", "2"], ["1/5", "1/2", "1"]],
        )
        reduced = matrix.without_label("b")
        assert reduced.labels == ("a", "c")
        assert reduced.value(0, 1) == 5

    def test_equality_and_hash(self) -> None:
        left = PairwiseMatrix.from_rows(("a", "b"), [["1", "3"], ["1/3", "1"]])
        right = PairwiseMatrix.identity(("a", "b")).judge(0, 1, 3)
        assert left == right
        assert hash(left) == hash(right)

    def test_value_checks_indices(self) -> None:
        matrix = PairwiseMatrix.identity(("a", "b"))
        with pytest.raises(InvalidMatrixError):
            matrix.value(0, 2)


class TestPriorityVector:
    def test_normalizes(self) -> None:
        vector = PriorityVector.from_values(("a", "b"), (2.0, 6.0))
        assert vector.weights == pytest.approx((0.25, 0.75))
        assert vector.weight("b") == pytest.approx(0.75)

    def test_rejects_unnormalized(self) -> None:
        with pytest.raises(InvalidMatrixError, match="Сумма"):
            PriorityVector(("a", "b"), (0.4, 0.4))

    def test_rejects_length_mismatch(self) -> None:
        with pytest.raises(InvalidMatrixError):
            PriorityVector(("a", "b"), (1.0,))


class TestLectureExample:
    """Эталонный пример лекции (выбор квартиры): веса и согласованность."""

    def setup_method(self) -> None:
        self.matrix = PairwiseMatrix.from_rows(LECTURE_LABELS, LECTURE_ROWS)

    def test_column_normalization_weights(self) -> None:
        weights = AhpCalculator.normalize(self.matrix)
        # Точный расчёт даёт 0.223 / 0.071 / 0.281 / 0.382 / 0.043;
        # в лекции из-за округления приведено 0.224 / 0.071 / 0.282 / 0.384 / 0.039.
        assert weights.weights == pytest.approx(LECTURE_WEIGHTS, abs=6e-3)
        assert sum(weights.weights) == pytest.approx(1.0)

    def test_eigenvector_weights(self) -> None:
        result = AhpCalculator.eigenvector(self.matrix)
        assert result.vector.rounded(2) == (0.22, 0.07, 0.28, 0.38, 0.04)

    def test_geometric_mean_weights(self) -> None:
        weights = AhpCalculator.geometric(self.matrix)
        assert weights.rounded(2) == (0.22, 0.07, 0.28, 0.38, 0.04)

    def test_consistency(self) -> None:
        report = AhpCalculator.consistency(self.matrix)
        assert report.order == 5
        assert report.random_index == pytest.approx(1.12)
        assert report.lambda_max == pytest.approx(5.0602, abs=1e-4)
        assert report.consistency_index == pytest.approx(0.0151, abs=1e-4)
        assert report.consistency_ratio == pytest.approx(0.0134, abs=1e-4)
        assert report.is_consistent

    def test_methods_agree(self) -> None:
        normalize = AhpCalculator.normalize(self.matrix).weights
        eigen = AhpCalculator.eigenvector(self.matrix).vector.weights
        geometric = AhpCalculator.geometric(self.matrix).weights
        assert normalize == pytest.approx(eigen, abs=2e-3)
        assert normalize == pytest.approx(geometric, abs=2e-3)


class TestPapathanasiouExample:
    """Эталонный пример главы 5 Papathanasiou & Ploskas (4 критерия)."""

    def setup_method(self) -> None:
        self.matrix = PairwiseMatrix.from_rows(PAP_LABELS, PAP_ROWS)

    def test_weights(self) -> None:
        assert AhpCalculator.normalize(self.matrix).weights == pytest.approx(PAP_WEIGHTS, abs=2e-3)
        assert AhpCalculator.eigenvector(self.matrix).vector.rounded(3) == PAP_WEIGHTS

    def test_consistency(self) -> None:
        report = AhpCalculator.consistency(self.matrix)
        assert report.lambda_max == pytest.approx(4.043, abs=1e-3)
        assert report.consistency_ratio == pytest.approx(0.0161, abs=1e-4)
        assert report.is_consistent


class TestConsistency:
    def test_identical_matrix_is_consistent(self) -> None:
        matrix = PairwiseMatrix.identity(("a", "b", "c", "d"))
        report = AhpCalculator.consistency(matrix)
        assert report.lambda_max == pytest.approx(4.0, abs=1e-9)
        assert report.consistency_index == pytest.approx(0.0, abs=1e-9)
        assert report.is_consistent

    def test_inconsistent_matrix(self) -> None:
        # A > B втрое, B > C втрое, но A > C лишь вдвое -> сильное противоречие.
        matrix = PairwiseMatrix.from_rows(
            ("a", "b", "c"),
            [["1", "3", "2"], ["1/3", "1", "3"], ["1/2", "1/3", "1"]],
        )
        report = AhpCalculator.consistency(matrix)
        assert report.consistency_ratio > 0.1
        assert not report.is_consistent

    def test_order_two(self) -> None:
        matrix = PairwiseMatrix.identity(("a", "b")).judge(0, 1, 9)
        report = AhpCalculator.consistency(matrix)
        # Для согласованной 2x2 lambda_max = 2, ИС = 0, ОС = 0.
        assert report.lambda_max == pytest.approx(2.0, abs=1e-9)
        assert report.consistency_ratio == 0.0

    def test_known_random_index_values(self) -> None:
        for order, expected in {3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32}.items():
            matrix = PairwiseMatrix.identity(tuple(f"k{i}" for i in range(order)))
            report = ConsistencyReport.from_eigenvalue(order, float(order))
            assert report.random_index == pytest.approx(expected)
            del matrix


class TestAggregate:
    def test_global_priorities(self) -> None:
        weights = PriorityVector(("c1", "c2"), (0.4, 0.6))
        local = {
            "c1": AhpCalculator.evaluate(
                PairwiseMatrix.from_rows(("a", "b"), [["1", "3"], ["1/3", "1"]]), "normalize"
            ),
            "c2": AhpCalculator.evaluate(
                PairwiseMatrix.from_rows(("a", "b"), [["1", "1/4"], ["4", "1"]]), "normalize"
            ),
        }
        aggregated, consistent = AhpCalculator.aggregate((("a", "A"), ("b", "B")), weights, local)
        assert consistent
        # A: 0.4*0.75 + 0.6*0.2 = 0.42; B: 0.4*0.25 + 0.6*0.8 = 0.58
        assert aggregated[0][2] == pytest.approx(0.42)
        assert aggregated[1][2] == pytest.approx(0.58)
        assert aggregated[1][3]["c2"] == pytest.approx(0.48)


class TestComparisonTask:
    def _task(self) -> ComparisonTask:
        self.criteria = ("quality", "cost", "location")
        self.alternatives = (("msu", "МГУ"), ("leti", "ЛЭТИ"), ("itmo", "ИТМО"))
        return ComparisonTask.create(
            task_id="t-1",
            owner_id="u-1",
            title="Выбор магистратуры",
            criteria=self.criteria,
            alternatives=self.alternatives,
        )

    def test_create_records_event(self) -> None:
        task = self._task()
        events = task.pull_events()
        assert len(events) == 1
        assert events[0].task_id == "t-1"
        assert task.pull_events() == ()

    def test_requires_criteria_and_alternatives(self) -> None:
        with pytest.raises(IncompleteTaskError):
            ComparisonTask.create("t", "u", "x", (), (("a", "A"),))
        with pytest.raises(IncompleteTaskError):
            ComparisonTask.create("t", "u", "x", ("c",), ())

    def test_judgements_record_consistency_events(self) -> None:
        task = self._task()
        task.pull_events()
        for i, j, value in [(0, 1, 3), (0, 2, 1), (1, 2, "1/4")]:
            task.set_criteria_judgement(i, j, value)
        events = task.pull_events()
        changes = [e for e in events if isinstance(e, CriteriaMatrixChanged)]
        assert len(changes) == 3
        assert task.criteria_matrix is not None
        assert task.criteria_matrix.size == 3

    def test_inconsistent_input_emits_violation(self) -> None:
        task = self._task()
        task.set_criteria_judgement(0, 1, 3)
        task.set_criteria_judgement(1, 2, 3)
        task.pull_events()
        task.set_criteria_judgement(0, 2, 2)
        events = task.pull_events()
        assert any(isinstance(e, ConsistencyViolated) for e in events)

    def test_alternative_matrix_lifecycle(self) -> None:
        task = self._task()
        task.set_alternative_judgement("cost", 0, 1, 2)
        task.pull_events()
        task.set_alternative_judgement("cost", 1, 2, 3)
        events = task.pull_events()
        assert any(
            isinstance(e, AlternativeMatrixChanged) and e.criterion == "cost" for e in events
        )

    def test_calculate_has_default_identity_matrices(self) -> None:
        task = self._task()
        # Сразу после создания матрица критериев и матрицы альтернатив
        # инициализируются единичными (все сравнения равны 1).
        assert task.criteria_matrix is not None
        assert task.criteria_matrix.size == 3
        assert set(task.alternative_matrices) == set(self.criteria)
        result = task.calculate()
        assert result.is_consistent
        # Все альтернативы равнозначны: одинаковые глобальные приоритеты.
        scores = {round(item.score, 6) for item in result.scores}
        assert scores == {round(1 / 3, 6)}
        assert all(item.rank == 1 for item in result.scores)

    def test_removed_criterion_is_restored_as_identity(self) -> None:
        task = self._task()
        task.set_alternative_judgement("cost", 0, 1, 3)
        task.remove_criterion("cost")
        task.add_criterion("cost")
        assert "cost" in task.alternative_matrices
        assert task.alternative_matrices["cost"].value(0, 1) == 1

    def test_full_calculation_produces_ranking(self) -> None:
        task = self._task()
        task.set_criteria_judgement(0, 1, 2)
        task.set_criteria_judgement(0, 2, 3)
        task.set_criteria_judgement(1, 2, 2)
        for code, matrix_rows in {
            "quality": [["1", "2", "3"], ["1/2", "1", "2"], ["1/3", "1/2", "1"]],
            "cost": [["1", "1/2", "1/3"], ["2", "1", "1/2"], ["3", "2", "1"]],
            "location": [["1", "2", "3"], ["1/2", "1", "2"], ["1/3", "1/2", "1"]],
        }.items():
            matrix = PairwiseMatrix.from_rows(("msu", "leti", "itmo"), matrix_rows)
            task.alternative_matrices[code] = matrix
        task.pull_events()
        result = task.calculate()
        assert result.is_consistent
        ranked = result.ranked()
        assert [item.alternative_id for item in ranked] == ["msu", "leti", "itmo"]
        assert ranked[0].score > ranked[1].score > ranked[2].score
        assert sum(item.score for item in ranked) == pytest.approx(1.0)
        assert result.criteria_weights.labels == self.criteria
        assert any(isinstance(e, RankingCalculated) for e in task.pull_events())
        assert task.result is result

    def test_add_and_remove_criterion_keeps_matrices_consistent(self) -> None:
        task = self._task()
        task.set_criteria_judgement(0, 1, 2)
        task.set_alternative_judgement("cost", 0, 1, 3)
        task.add_criterion("reviews")
        assert task.criteria[-1] == "reviews"
        assert task.criteria_matrix is not None
        assert task.criteria_matrix.size == 4
        task.remove_criterion("quality")
        assert "quality" not in task.criteria
        assert task.criteria_matrix is not None
        assert task.criteria_matrix.size == 3

    def test_remove_last_criterion_rejected(self) -> None:
        task = ComparisonTask.create("t", "u", "x", ("only",), (("a", "A"),))
        with pytest.raises(IncompleteTaskError, match="хотя бы один критерий"):
            task.remove_criterion("only")

    def test_add_and_remove_alternative(self) -> None:
        task = self._task()
        task.set_alternative_judgement("cost", 0, 1, 2)
        task.add_alternative("spbpu", "СПбПУ")
        assert len(task.alternatives) == 4
        assert task.alternative_matrices["cost"].size == 4
        task.remove_alternative("spbpu")
        assert len(task.alternatives) == 3
        assert task.alternative_matrices["cost"].size == 3

    def test_remove_last_alternative_rejected(self) -> None:
        task = ComparisonTask.create("t", "u", "x", ("c",), (("a", "A"),))
        with pytest.raises(IncompleteTaskError, match="хотя бы одна альтернатива"):
            task.remove_alternative("a")

    def test_matrix_labels_validated(self) -> None:
        with pytest.raises(IncompleteTaskError, match="Метки матрицы критериев"):
            ComparisonTask(
                id="t",
                owner_id="u",
                title="x",
                criteria=("a", "b"),
                alternatives=(("x", "X"),),
                criteria_matrix=PairwiseMatrix.identity(("a", "c")),
            )
