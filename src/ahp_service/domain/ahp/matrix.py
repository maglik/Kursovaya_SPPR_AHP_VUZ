"""Матрица попарных сравнений — объект-значение AHP."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction

from ahp_service.domain.ahp.saaty import validate_saaty
from ahp_service.domain.shared.errors import InvalidMatrixError


@dataclass(frozen=True, eq=False)
class PairwiseMatrix:
    """Положительная обратносимметричная матрица попарных сравнений.

    Хранит только нижнитреугольные прямые значения ``upper`` (i > j) и
    токенизированную метку ``token`` (``"k"`` — суждение ЛПР,
    ``"r"`` — обратное к нему). Это гарантирует обратную симметричность
    и диагональ из единиц по построению.
    """

    labels: tuple[str, ...]
    _upper: tuple[tuple[Fraction, ...], ...]
    _tokens: tuple[tuple[str, ...], ...] | None

    @classmethod
    def identity(cls, labels: Sequence[str]) -> PairwiseMatrix:
        """Матрица, в которой все элементы считаются равными."""
        names = _normalize_labels(labels)
        size = len(names)
        upper = tuple(tuple(Fraction(1) for _ in range(i)) for i in range(size))
        tokens = tuple(tuple("r" for _ in range(i)) for i in range(size))
        return cls(labels=names, _upper=upper, _tokens=tokens)

    @classmethod
    def from_rows(
        cls,
        labels: Sequence[str],
        rows: Iterable[Iterable[Fraction | int | str]],
    ) -> PairwiseMatrix:
        """Создать матрицу из полной таблицы, проверив обратную симметричность."""
        names = _normalize_labels(labels)
        size = len(names)
        table = [[_coerce(value) for value in row] for row in rows]
        if len(table) != size:
            raise InvalidMatrixError(f"Ожидалось строк матрицы: {size}, получено: {len(table)}")
        for i, row in enumerate(table):
            if len(row) != size:
                raise InvalidMatrixError(f"Строка {i} имеет длину {len(row)}, ожидалась {size}")
            for value in row:
                validate_saaty(value)
            if row[i] != 1:
                raise InvalidMatrixError("Элементы главной диагонали должны равняться 1")
        for i in range(size):
            for j in range(i + 1, size):
                if table[i][j] * table[j][i] != 1:
                    raise InvalidMatrixError(
                        "Матрица должна быть обратносимметричной: a[i][j] = 1 / a[j][i]"
                    )
        upper = tuple(tuple(table[i][j] for j in range(i)) for i in range(size))
        tokens = tuple(tuple("k" for _ in range(i)) for i in range(size))
        return cls(labels=names, _upper=upper, _tokens=tokens)

    @property
    def size(self) -> int:
        return len(self.labels)

    def __post_init__(self) -> None:
        if len(self._upper) != self.size:
            raise InvalidMatrixError("Размер верхней пирамиды не совпадает с числом меток")
        for i, row in enumerate(self._upper):
            if len(row) != i:
                raise InvalidMatrixError("Верхняя пирамида должна быть треугольной")
            for value in row:
                validate_saaty(value)
        if self._tokens is not None:
            if len(self._tokens) != self.size:
                raise InvalidMatrixError("Размер токенов не совпадает с числом меток")
            for i, row in enumerate(self._tokens):
                if len(row) != i:
                    raise InvalidMatrixError("Пирамида токенов должна быть треугольной")
                for token in row:
                    if token not in ("k", "r"):
                        raise InvalidMatrixError(f"Неизвестный токен суждения: {token!r}")
        if self.size == 0:
            raise InvalidMatrixError("Список меток матрицы не может быть пустым")
        if len(set(self.labels)) != self.size:
            raise InvalidMatrixError("Метки матрицы должны быть уникальными")

    def index_of(self, label: str) -> int:
        try:
            return self.labels.index(label)
        except ValueError as exc:
            raise InvalidMatrixError(f"Метка {label!r} отсутствует в матрице") from exc

    def is_judged(self, i: int, j: int) -> bool:
        """Было ли суждение по паре явно задано пользователем."""
        if i == j:
            return True
        a, b = (i, j) if i > j else (j, i)
        return self._tokens is None or self._tokens[a][b] == "k"

    def judge(self, i: int, j: int, value: Fraction | int | str) -> PairwiseMatrix:
        """Задать суждение между элементами ``i`` и ``j`` (``value`` — ``a[i][j]``)."""
        _check_index(i, self.size)
        _check_index(j, self.size)
        if i == j:
            raise InvalidMatrixError("Нельзя изменить сравнение элемента с самим собой")
        coerced = _coerce(value)
        validate_saaty(coerced)
        a, b = (i, j) if i > j else (j, i)
        direct = coerced if a == i else Fraction(1) / coerced
        upper = _replace(self._upper, a, b, direct)
        tokens = _replace(self._tokens, a, b, "k")
        return PairwiseMatrix(labels=self.labels, _upper=upper, _tokens=tokens)

    def reset(self, i: int, j: int) -> PairwiseMatrix:
        """Вернуть паре значение по умолчанию (1), отметив суждение как невыбранное."""
        _check_index(i, self.size)
        _check_index(j, self.size)
        if i == j:
            return self
        a, b = (i, j) if i > j else (j, i)
        upper = _replace(self._upper, a, b, Fraction(1))
        tokens = _replace(self._tokens, a, b, "r")
        return PairwiseMatrix(labels=self.labels, _upper=upper, _tokens=tokens)

    def value(self, i: int, j: int) -> Fraction:
        _check_index(i, self.size)
        _check_index(j, self.size)
        if i == j:
            return Fraction(1)
        if i > j:
            return self._upper[i][j]
        return Fraction(1) / self._upper[j][i]

    def token(self, i: int, j: int) -> str:
        _check_index(i, self.size)
        _check_index(j, self.size)
        if i == j:
            return "k"
        a, b = (i, j) if i > j else (j, i)
        if self._tokens is None:
            return "k"
        return self._tokens[a][b]

    def rows(self) -> tuple[tuple[Fraction, ...], ...]:
        return tuple(tuple(self.value(i, j) for j in range(self.size)) for i in range(self.size))

    def with_label(self, label: str) -> PairwiseMatrix:
        """Добавить элемент с нейтральными сравнениями (все суждения = 1)."""
        if label in self.labels:
            raise InvalidMatrixError(f"Метка {label!r} уже есть в матрице")
        size = self.size
        upper = (*self._upper, tuple(Fraction(1) for _ in range(size)))
        tokens = (*(self._tokens or ()), tuple("r" for _ in range(size)))
        return PairwiseMatrix(
            labels=(*self.labels, label),
            _upper=upper,
            _tokens=tokens,
        )

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> PairwiseMatrix:
        """Восстановить матрицу из представления :meth:`to_dict`."""
        if not isinstance(data.get("labels"), list | tuple):
            raise InvalidMatrixError("В сериализованной матрице отсутствуют метки")
        if not isinstance(data.get("values"), list | tuple):
            raise InvalidMatrixError("В сериализованной матрице отсутствуют значения")
        matrix = cls.from_rows(data["labels"], data["values"])  # type: ignore[arg-type]
        tokens = data.get("tokens")
        if isinstance(tokens, list | tuple):
            rows = [tuple(str(row[j]) for j in range(i)) for i, row in enumerate(tokens)]
            matrix = cls(labels=matrix.labels, _upper=matrix._upper, _tokens=tuple(rows))
        return matrix

    def without_label(self, label: str) -> PairwiseMatrix:
        """Удалить строку и столбец с указанной меткой."""
        index = self.index_of(label)
        kept = [k for k in range(self.size) if k != index]
        kept_count = len(kept)
        upper = tuple(
            tuple(self.value(kept[i], kept[j]) for j in range(i)) for i in range(kept_count)
        )
        tokens = tuple(
            tuple(self.token(kept[i], kept[j]) for j in range(i)) for i in range(kept_count)
        )
        return PairwiseMatrix(
            labels=tuple(self.labels[k] for k in kept), _upper=upper, _tokens=tokens
        )

    def to_dict(self) -> dict:
        """Сериализуемое представление (полная таблица строк)."""
        return {
            "labels": list(self.labels),
            "values": [
                [
                    str(self.value(i, j).numerator)
                    if self.value(i, j).denominator == 1
                    else f"{self.value(i, j).numerator}/{self.value(i, j).denominator}"
                    for j in range(self.size)
                ]
                for i in range(self.size)
            ],
            "tokens": [[self.token(i, j) for j in range(self.size)] for i in range(self.size)],
        }

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, PairwiseMatrix):
            return NotImplemented
        if self.labels != other.labels:
            return False
        left = (self._upper, self._tokens)
        right = (other._upper, other._tokens)
        return left == right

    def __hash__(self) -> int:
        return hash((self.labels, self._upper, self._tokens))

    def __repr__(self) -> str:
        return f"PairwiseMatrix(labels={self.labels!r}, size={self.size})"


def _coerce(value: Fraction | int | str) -> Fraction:
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int):
        return Fraction(value)
    raw = value.strip()
    try:
        return Fraction(raw)
    except (ValueError, ZeroDivisionError) as exc:
        raise InvalidMatrixError(f"Некорректное числовое значение: {value!r}") from exc


def _normalize_labels(labels: Sequence[str]) -> tuple[str, ...]:
    names = tuple(str(label) for label in labels)
    if not names:
        raise InvalidMatrixError("Список меток матрицы не может быть пустым")
    if len(set(names)) != len(names):
        raise InvalidMatrixError("Метки матрицы должны быть уникальными")
    return names


def _check_index(index: int, size: int) -> None:
    if not 0 <= index < size:
        raise InvalidMatrixError(f"Индекс {index} вне диапазона 0..{size - 1}")


def _replace(pyramid: tuple[tuple, ...], row: int, column: int, value) -> tuple[tuple, ...]:
    rows = [list(item) for item in pyramid]
    rows[row][column] = value
    return tuple(tuple(item) for item in rows)


_UPPER_VALUES = frozenset(Fraction(k) for k in range(1, 10))
