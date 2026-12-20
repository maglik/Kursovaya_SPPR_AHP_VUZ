"""Значения шкалы Саати 1–9 и обратные им дроби."""

from __future__ import annotations

from fractions import Fraction

from ahp_service.domain.shared.errors import InvalidMatrixError

_RAW_VALUES: tuple[Fraction, ...] = (
    Fraction(1, 9),
    Fraction(1, 8),
    Fraction(1, 7),
    Fraction(1, 6),
    Fraction(1, 5),
    Fraction(1, 4),
    Fraction(1, 3),
    Fraction(1, 2),
    Fraction(1),
    Fraction(2),
    Fraction(3),
    Fraction(4),
    Fraction(5),
    Fraction(6),
    Fraction(7),
    Fraction(8),
    Fraction(9),
)

SAATY_VALUES: frozenset[Fraction] = frozenset(_RAW_VALUES)

MAX_VALUE = Fraction(9)
MIN_VALUE = Fraction(1, 9)


def parse_saaty(text: str) -> Fraction:
    """Преобразовать строку вида ``"3"``, ``"1/3"`` или ``"0.5"`` в значение шкалы."""
    raw = text.strip().replace(",", ".")
    if not raw:
        raise InvalidMatrixError("Пустое значение шкалы Саати")
    try:
        value = Fraction(raw)
    except (ValueError, ZeroDivisionError) as exc:
        raise InvalidMatrixError(f"Некорректное значение шкалы Саати: {text!r}") from exc
    if not _is_allowed(value):
        raise InvalidMatrixError(
            f"Значение {text!r} не входит в шкалу Саати 1–9 (и обратные дроби)"
        )
    return value


def format_saaty(value: Fraction) -> str:
    """Строковое представление значения шкалы: ``3``, ``1/3``."""
    if value.denominator == 1:
        return str(value.numerator)
    return f"{value.numerator}/{value.denominator}"


def validate_saaty(value: Fraction) -> Fraction:
    """Проверить, что значение принадлежит шкале Саати 1–9 (включая ``0.5`` и т.п.)."""
    if value <= 0:
        raise InvalidMatrixError("Значение шкалы Саати должно быть положительным")
    if is_direct_saaty(value):
        return value
    inverse = Fraction(1) / value
    if is_direct_saaty(inverse):
        return inverse
    raise InvalidMatrixError(f"Значение {value} не входит в шкалу Саати 1–9 (и обратные дроби)")


def is_direct_saaty(value: Fraction) -> bool:
    """Является ли значение прямым баллом шкалы 1–9 (а не обратной дробью)."""
    return value.denominator == 1 and 1 <= value <= 9


def _is_allowed(value: Fraction) -> bool:
    if value <= 0:
        return False
    if is_direct_saaty(value):
        return True
    return is_direct_saaty(1 / value)
