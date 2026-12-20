"""REST API сервиса: аутентификация, каталог, задачи AHP (OpenAPI на /docs)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from ahp_service.application.services.tasks import NotFoundError
from ahp_service.domain.identity import Roles, User
from ahp_service.domain.shared.errors import DomainError
from ahp_service.presentation.deps import current_user

router = APIRouter(tags=["api"])


def _user(request: Request) -> User:
    user = current_user(request)
    if user is None:
        raise HTTPException(status_code=401, detail="Требуется вход")
    return user


def _admin(request: Request) -> User:
    user = _user(request)
    if user.role != Roles.ADMIN:
        raise HTTPException(status_code=403, detail="Нужны права администратора")
    return user


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/me")
def me(user: User = Depends(_user)) -> dict[str, object]:
    return {"id": user.id, "username": user.username, "role": user.role, "name": user.display_name}


@router.get("/programs")
def programs(request: Request) -> list[dict[str, object]]:
    catalog = request.app.state.catalog
    return [
        {
            "id": item.id,
            "title": item.title,
            "university": item.university_name,
            "city": item.city,
            "tuition_rub": item.tuition_rub,
            "study_form": item.study_form,
            "rating": item.rating,
            "reviews_count": item.reviews_count,
        }
        for item in catalog.list_programs()
    ]


@router.get("/programs/{program_id}")
def program_detail(request: Request, program_id: int) -> JSONResponse:
    try:
        detail = request.app.state.catalog.get_program_detail(program_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return JSONResponse(
        {
            "id": detail.id,
            "title": detail.title,
            "university": detail.university_name,
            "city": detail.city,
            "tuition_rub": detail.tuition_rub,
            "rating": detail.rating,
            "reviews": detail.reviews,
        }
    )


@router.get("/criteria")
def criteria(request: Request) -> list[dict[str, object]]:
    return [
        {
            "code": item.code,
            "name": item.name,
            "direction": item.direction,
            "active": item.active,
        }
        for item in request.app.state.catalog.list_criteria(active_only=True)
    ]


@router.get("/tasks")
def tasks(request: Request, user: User = Depends(_user)) -> list[dict[str, object]]:
    return [
        {
            "id": item.id,
            "title": item.title,
            "criteria_count": item.criteria_count,
            "alternatives_count": item.alternatives_count,
            "has_result": item.has_result,
            "winner": item.winner_name,
        }
        for item in request.app.state.tasks.list_tasks(str(user.id))
    ]


@router.get("/tasks/{task_id}/result")
def task_result(request: Request, task_id: str, user: User = Depends(_user)) -> dict[str, object]:
    try:
        task = request.app.state.tasks.get_task(str(user.id), task_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if task.result is None:
        raise HTTPException(status_code=409, detail="Расчёт ещё не выполнен")
    view = request.app.state.tasks.to_view(task.result)
    return {
        "task_id": task.id,
        "method": view.method,
        "is_consistent": view.is_consistent,
        "criteria_weights": view.criteria_weights,
        "criteria_consistency": {
            "lambda_max": view.criteria_consistency.lambda_max,
            "consistency_index": view.criteria_consistency.consistency_index,
            "consistency_ratio": view.criteria_consistency.consistency_ratio,
            "is_consistent": view.criteria_consistency.is_consistent,
        },
        "ranking": [
            {
                "rank": row.rank,
                "id": row.alternative_id,
                "name": row.alternative_name,
                "score": row.score,
                "contributions": row.contributions,
            }
            for row in view.rows
        ],
    }


@router.get("/admin/events")
def recent_events(
    request: Request, limit: int = 20, _: User = Depends(_admin)
) -> list[dict[str, object]]:
    with request.app.state.uow_factory() as uow:
        return uow.event_log.list_recent(limit=limit)


@router.get("/tasks/{task_id}/portfolio")
def task_portfolio(
    request: Request,
    task_id: str,
    user: User = Depends(_user),
    budget_rub: int = 1000000,
    min_programs: int = 1,
    max_programs: int = 3,
) -> dict[str, object]:
    """Решить задачу MILO выбора портфеля программ по AHP-оценкам (Pyomo/HiGHS)."""
    mandatory = request.query_params.getlist("mandatory")
    try:
        solution = request.app.state.portfolio.solve(
            str(user.id),
            task_id,
            budget_rub=budget_rub,
            min_programs=min_programs,
            max_programs=max_programs,
            mandatory_ids=mandatory,
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DomainError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {
        "task_id": task_id,
        "solver": solution.method,
        "status": solution.status,
        "message": solution.message,
        "total_score": solution.total_score,
        "total_cost_rub": solution.total_cost_rub,
        "selected": [
            {
                "id": item.option_id,
                "name": item.name,
                "score": item.score,
                "cost_rub": item.cost_rub,
            }
            for item in solution.selected
        ],
    }
