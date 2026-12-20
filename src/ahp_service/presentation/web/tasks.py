"""Веб-страницы задач AHP: создание, сравнения, расчёт, рейтинг."""

from __future__ import annotations

from contextlib import suppress
from urllib.parse import quote

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from ahp_service.application.services.tasks import NotFoundError, ValidationError
from ahp_service.domain.ahp.saaty import parse_saaty
from ahp_service.domain.shared.errors import DomainError
from ahp_service.presentation.deps import require_user
from ahp_service.presentation.templating import render

router = APIRouter(tags=["web-ahp"])

SAATY_SCALE = [
    (1, "Равная важность"),
    (2, "Промежуточная оценка"),
    (3, "Умеренное превосходство"),
    (4, "Промежуточная оценка"),
    (5, "Сильное превосходство"),
    (6, "Промежуточная оценка"),
    (7, "Очень сильное превосходство"),
    (8, "Промежуточная оценка"),
    (9, "Абсолютное превосходство"),
]


@router.get("/tasks", response_class=HTMLResponse)
def tasks_page(request: Request) -> HTMLResponse:
    user = require_user(request)
    tasks = request.app.state.tasks.list_tasks(str(user.id))
    return render(request, "tasks.html", {"title": "Мои задачи выбора", "tasks": tasks})


@router.get("/tasks/new", response_class=HTMLResponse)
def new_task_page(request: Request, error: str | None = None) -> HTMLResponse:
    require_user(request)
    catalog = request.app.state.catalog
    return render(
        request,
        "task_new.html",
        {
            "title": "Новая задача выбора",
            "criteria": catalog.list_criteria(active_only=True),
            "programs": catalog.list_programs(),
            "error": error,
        },
    )


@router.post("/tasks")
async def create_task(
    request: Request,
    title: str = Form(...),
    criteria: list[str] = Form(default=[]),
    programs: list[int] = Form(default=[]),
) -> RedirectResponse:
    user = require_user(request)
    catalog = request.app.state.catalog
    if len(programs) < 2:
        return RedirectResponse("/tasks/new?error=need_two", status_code=303)
    if not criteria:
        return RedirectResponse("/tasks/new?error=need_criteria", status_code=303)
    available = {program.id: program for program in catalog.list_programs()}
    selected = [(str(pid), available[pid].title) for pid in programs if pid in available]
    try:
        task = request.app.state.tasks.create_task(str(user.id), title, list(criteria), selected)
    except (ValidationError, DomainError):
        return RedirectResponse("/tasks/new?error=invalid", status_code=303)
    return RedirectResponse(f"/tasks/{task.id}", status_code=303)


@router.get("/tasks/{task_id}", response_class=HTMLResponse)
def task_page(request: Request, task_id: str, error: str | None = None) -> HTMLResponse:
    user = require_user(request)
    tasks = request.app.state.tasks
    catalog = request.app.state.catalog
    try:
        task = tasks.get_task(str(user.id), task_id)
    except NotFoundError:
        return render(request, "not_found.html", {"title": "Не найдено"}, status_code=404)
    criteria_meta = {criterion.code: criterion for criterion in catalog.list_criteria()}
    programs_meta = {
        str(program.id): program for program in catalog.list_programs(include_archived=True)
    }
    from ahp_service.domain.ahp.calculator import AhpCalculator
    from ahp_service.domain.ahp.matrix import PairwiseMatrix

    alt_ids = tuple(alt_id for alt_id, _ in task.alternatives)
    criteria_matrix = task.criteria_matrix or PairwiseMatrix.identity(task.criteria)
    alt_matrices = {
        code: task.alternative_matrices.get(code) or PairwiseMatrix.identity(alt_ids)
        for code in task.criteria
    }
    criteria_consistency = AhpCalculator.consistency(criteria_matrix)
    alt_consistency = {
        code: AhpCalculator.consistency(matrix) for code, matrix in alt_matrices.items()
    }
    alt_coverage = {
        code: sum(
            1
            for i in range(matrix.size)
            for j in range(i + 1, matrix.size)
            if matrix.is_judged(i, j)
        )
        for code, matrix in alt_matrices.items()
    }
    return render(
        request,
        "task.html",
        {
            "title": task.title,
            "task": task,
            "criteria_meta": criteria_meta,
            "programs_meta": programs_meta,
            "saaty_scale": SAATY_SCALE,
            "criteria_matrix": criteria_matrix,
            "alt_matrices": alt_matrices,
            "criteria_consistency": criteria_consistency,
            "alt_consistency": alt_consistency,
            "alt_coverage": alt_coverage,
            "error": error,
        },
    )


@router.post("/tasks/{task_id}/criteria-judgement")
def set_criteria_judgement(
    request: Request,
    task_id: str,
    i: int = Form(...),
    j: int = Form(...),
    value: str = Form(...),
) -> RedirectResponse:
    user = require_user(request)
    tasks = request.app.state.tasks
    try:
        parsed = parse_saaty(value)
        tasks.set_criteria_judgement(str(user.id), task_id, i, j, parsed)
    except DomainError as exc:
        return RedirectResponse(f"/tasks/{task_id}?error={quote(str(exc))}", status_code=303)
    return RedirectResponse(f"/tasks/{task_id}#criteria-matrix", status_code=303)


@router.post("/tasks/{task_id}/alternative-judgement")
def set_alternative_judgement(
    request: Request,
    task_id: str,
    criterion: str = Form(...),
    i: int = Form(...),
    j: int = Form(...),
    value: str = Form(...),
) -> RedirectResponse:
    user = require_user(request)
    tasks = request.app.state.tasks
    try:
        parsed = parse_saaty(value)
        tasks.set_alternative_judgement(str(user.id), task_id, criterion, i, j, parsed)
    except DomainError as exc:
        return RedirectResponse(
            f"/tasks/{task_id}?error={quote(str(exc))}#alt-{criterion}", status_code=303
        )
    return RedirectResponse(f"/tasks/{task_id}#alt-{criterion}", status_code=303)


@router.post("/tasks/{task_id}/criteria-judgement/reset")
def reset_criteria_judgement(
    request: Request, task_id: str, i: int = Form(...), j: int = Form(...)
) -> RedirectResponse:
    user = require_user(request)
    request.app.state.tasks.reset_criteria_judgement(str(user.id), task_id, i, j)
    return RedirectResponse(f"/tasks/{task_id}#criteria-matrix", status_code=303)


@router.post("/tasks/{task_id}/alternative-judgement/reset")
def reset_alternative_judgement(
    request: Request,
    task_id: str,
    criterion: str = Form(...),
    i: int = Form(...),
    j: int = Form(...),
) -> RedirectResponse:
    user = require_user(request)
    request.app.state.tasks.reset_alternative_judgement(str(user.id), task_id, criterion, i, j)
    return RedirectResponse(f"/tasks/{task_id}#alt-{criterion}", status_code=303)


@router.post("/tasks/{task_id}/calculate")
def calculate(request: Request, task_id: str, method: str = Form("normalize")) -> RedirectResponse:
    user = require_user(request)
    tasks = request.app.state.tasks
    try:
        tasks.calculate(str(user.id), task_id, method)
    except DomainError as exc:
        return RedirectResponse(f"/tasks/{task_id}?error={quote(str(exc))}", status_code=303)
    return RedirectResponse(f"/tasks/{task_id}/result", status_code=303)


@router.get("/tasks/{task_id}/result", response_class=HTMLResponse)
def result_page(
    request: Request, task_id: str, sort: str = "rank", order: str = "asc"
) -> HTMLResponse:
    user = require_user(request)
    tasks = request.app.state.tasks
    catalog = request.app.state.catalog
    try:
        task = tasks.get_task(str(user.id), task_id)
    except NotFoundError:
        return render(request, "not_found.html", {"title": "Не найдено"}, status_code=404)
    view = tasks.to_view(task.result) if task.result is not None else None
    if view is not None and sort != "rank":
        reverse = order == "desc"
        if sort in view.criteria_weights:
            view.rows.sort(key=lambda row: row.contributions.get(sort, 0.0), reverse=reverse)
        elif sort == "name":
            view.rows.sort(key=lambda row: row.alternative_name.lower(), reverse=reverse)
        elif sort == "score":
            view.rows.sort(key=lambda row: row.score, reverse=reverse)
    criteria_meta = {criterion.code: criterion for criterion in catalog.list_criteria()}
    scenarios = tasks.list_scenarios(user.id or 0)
    return render(
        request,
        "result.html",
        {
            "title": f"Рейтинг: {task.title}",
            "task": task,
            "view": view,
            "criteria_meta": criteria_meta,
            "scenarios": scenarios,
            "sort": sort,
            "order": order,
        },
    )


@router.get("/tasks/{task_id}/history", response_class=HTMLResponse)
def history_page(request: Request, task_id: str) -> HTMLResponse:
    user = require_user(request)
    tasks = request.app.state.tasks
    try:
        task = tasks.get_task(str(user.id), task_id)
        snapshots = tasks.list_snapshots(str(user.id), task_id)
    except NotFoundError:
        return render(request, "not_found.html", {"title": "Не найдено"}, status_code=404)
    return render(
        request,
        "history.html",
        {"title": f"История расчётов: {task.title}", "task": task, "snapshots": snapshots},
    )


@router.get("/tasks/{task_id}/history/{snapshot_id}", response_class=HTMLResponse)
def snapshot_page(request: Request, task_id: str, snapshot_id: int) -> HTMLResponse:
    user = require_user(request)
    tasks = request.app.state.tasks
    catalog = request.app.state.catalog
    try:
        task = tasks.get_task(str(user.id), task_id)
        snapshot = tasks.get_snapshot(str(user.id), task_id, snapshot_id)
    except NotFoundError:
        return render(request, "not_found.html", {"title": "Не найдено"}, status_code=404)
    view = tasks.to_view(snapshot.result)
    criteria_meta = {criterion.code: criterion for criterion in catalog.list_criteria()}
    return render(
        request,
        "snapshot.html",
        {
            "title": f"Снимок расчёта: {task.title}",
            "task": task,
            "snapshot": snapshot,
            "view": view,
            "criteria_meta": criteria_meta,
        },
    )


@router.post("/tasks/{task_id}/scenarios")
def create_scenario(request: Request, task_id: str, name: str = Form(...)) -> RedirectResponse:
    user = require_user(request)
    tasks = request.app.state.tasks
    try:
        tasks.save_scenario(str(user.id), task_id, name)
    except DomainError as exc:
        return RedirectResponse(f"/tasks/{task_id}/result?error={quote(str(exc))}", status_code=303)
    return RedirectResponse("/scenarios?saved=1", status_code=303)


@router.get("/scenarios", response_class=HTMLResponse)
def scenarios_page(request: Request, saved: str | None = None) -> HTMLResponse:
    user = require_user(request)
    tasks = request.app.state.tasks
    scenarios = tasks.list_scenarios(user.id or 0)
    titles: dict[str, str] = {}
    for scenario in scenarios:
        try:
            titles[scenario.task_id] = tasks.get_task(str(user.id), scenario.task_id).title
        except NotFoundError:
            titles[scenario.task_id] = "—"
    return render(
        request,
        "scenarios.html",
        {
            "title": "Сохранённые сценарии",
            "scenarios": scenarios,
            "task_titles": titles,
            "saved": saved,
        },
    )


@router.post("/scenarios/{scenario_id}/delete")
def delete_scenario(request: Request, scenario_id: int) -> RedirectResponse:
    user = require_user(request)
    with suppress(NotFoundError):
        request.app.state.tasks.delete_scenario(user.id or 0, scenario_id)
    return RedirectResponse("/scenarios", status_code=303)


# --------------------------------------------------------------------------- #
# Оптимизация портфеля программ (Pyomo/MILO) по AHP-оценкам
# --------------------------------------------------------------------------- #


@router.get("/tasks/{task_id}/portfolio", response_class=HTMLResponse)
def portfolio_page(
    request: Request,
    task_id: str,
    budget_rub: int | None = None,
    min_programs: int = 1,
    max_programs: int = 3,
    mandatory: list[str] | None = None,
) -> HTMLResponse:
    user = require_user(request)
    tasks = request.app.state.tasks
    portfolio = request.app.state.portfolio
    try:
        task = tasks.get_task(str(user.id), task_id)
    except NotFoundError:
        return render(request, "not_found.html", {"title": "Не найдено"}, status_code=404)
    try:
        options, _ = portfolio.build_options(str(user.id), task_id)
    except DomainError:
        options = []
    default_budget = budget_rub
    if default_budget is None:
        default_budget = sum(item.cost_rub for item in options) or 0
    solution = None
    error = None
    if options and budget_rub is not None:
        try:
            solution = portfolio.solve(
                str(user.id),
                task_id,
                budget_rub=budget_rub,
                min_programs=min_programs,
                max_programs=max_programs,
                mandatory_ids=mandatory or [],
            )
        except DomainError as exc:
            error = str(exc)
    return render(
        request,
        "portfolio.html",
        {
            "title": f"Оптимальный портфель программ: {task.title}",
            "task": task,
            "options": options,
            "solution": solution,
            "error": error,
            "solver_method": portfolio.solver_method,
            "pyomo_available": portfolio.pyomo_available,
            "budget_rub": default_budget,
            "min_programs": min_programs,
            "max_programs": max_programs,
            "mandatory": mandatory or [],
            "has_result": task.result is not None,
        },
    )


@router.post("/tasks/{task_id}/delete")
def delete_task(request: Request, task_id: str) -> RedirectResponse:
    user = require_user(request)
    request.app.state.tasks.delete_task(str(user.id), task_id)
    return RedirectResponse("/tasks", status_code=303)


@router.get("/compare", response_class=HTMLResponse)
def compare_page(request: Request) -> HTMLResponse:
    require_user(request)
    catalog = request.app.state.catalog
    programs = catalog.list_programs()
    selected = []
    for raw in request.query_params.getlist("ids"):
        try:
            selected.append(catalog.get_program_detail(int(raw)))
        except (NotFoundError, ValueError):
            continue
    return render(
        request,
        "compare.html",
        {"title": "Сравнение программ", "programs": programs, "selected": selected},
    )
