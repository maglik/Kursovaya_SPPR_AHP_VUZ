"""Шаблоны Jinja2: общие контексты и вспомогательные фильтры."""

from __future__ import annotations

from typing import Any

from fastapi import Request

from ahp_service.presentation.deps import current_user


def render(
    request: Request, template: str, context: dict[str, Any] | None = None, status_code: int = 200
):
    templates = request.app.state.templates
    data: dict[str, Any] = {"request": request, "user": current_user(request)}
    if context:
        data.update(context)
    return templates.TemplateResponse(request, template, data, status_code=status_code)


def format_money(value: int | float) -> str:
    try:
        return f"{int(value):,}".replace(",", "\u00a0") + " ₽"
    except (TypeError, ValueError):
        return "—"


def format_percent(value: float, digits: int = 1) -> str:
    try:
        return f"{value * 100:.{digits}f} %"
    except (TypeError, ValueError):
        return "—"


def format_number(value: float, digits: int = 4) -> str:
    try:
        return f"{value:.{digits}f}"
    except (TypeError, ValueError):
        return "—"
