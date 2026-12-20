"""Веб-страницы справочника: программы, детали, отзывы, фильтрация."""

from __future__ import annotations

from contextlib import suppress

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from ahp_service.application.services.tasks import NotFoundError, ValidationError
from ahp_service.presentation.deps import current_user, require_admin, require_user
from ahp_service.presentation.templating import render

router = APIRouter(tags=["web-catalog"])


@router.get("/programs", response_class=HTMLResponse)
def programs_page(
    request: Request,
    city: str | None = None,
    max_tuition: int | None = None,
    study_form: str | None = None,
    dormitory: str | None = None,
    q: str | None = None,
) -> HTMLResponse:
    catalog = request.app.state.catalog
    programs = catalog.list_programs()
    filtered = programs
    if city:
        filtered = [item for item in filtered if item.city.lower() == city.lower()]
    if max_tuition:
        filtered = [item for item in filtered if item.tuition_rub <= max_tuition]
    if study_form:
        filtered = [item for item in filtered if item.study_form.lower() == study_form.lower()]
    if dormitory == "1":
        filtered = [item for item in filtered if item.dormitory]
    if q:
        needle = q.lower()
        filtered = [
            item
            for item in filtered
            if needle in item.title.lower()
            or needle in item.direction.lower()
            or needle in item.university_name.lower()
        ]
    filtered.sort(key=lambda item: item.rating, reverse=True)
    cities = sorted({item.city for item in programs if item.city})
    return render(
        request,
        "programs.html",
        {
            "title": "Программы магистратуры",
            "programs": filtered,
            "total": len(programs),
            "cities": cities,
            "filters": {
                "city": city or "",
                "max_tuition": max_tuition or "",
                "study_form": study_form or "",
                "dormitory": dormitory or "",
                "q": q or "",
            },
        },
    )


@router.get("/programs/{program_id}", response_class=HTMLResponse)
def program_detail(request: Request, program_id: int) -> HTMLResponse:
    catalog = request.app.state.catalog
    try:
        detail = catalog.get_program_detail(program_id)
    except NotFoundError:
        return render(request, "not_found.html", {"title": "Не найдено"}, status_code=404)
    return render(
        request,
        "program_detail.html",
        {"title": detail.title, "program": detail, "user": current_user(request)},
    )


@router.post("/programs/{program_id}/reviews")
def add_review(
    request: Request,
    program_id: int,
    author: str = Form(...),
    rating: int = Form(5),
    text: str = Form(""),
) -> RedirectResponse:
    require_user(request)
    catalog = request.app.state.catalog
    try:
        catalog.add_review(program_id, author, rating, text)
    except (ValidationError, NotFoundError):
        return RedirectResponse(f"/programs/{program_id}?error=1", status_code=303)
    return RedirectResponse(f"/programs/{program_id}#reviews", status_code=303)


@router.post("/reviews/{review_id}/delete")
def delete_review(
    request: Request, review_id: int, program_id: int = Form(...)
) -> RedirectResponse:
    require_admin(request)
    request.app.state.catalog.delete_review(review_id)
    return RedirectResponse(f"/programs/{program_id}#reviews", status_code=303)


@router.get("/admin", response_class=HTMLResponse)
def admin_page(request: Request) -> HTMLResponse:
    require_admin(request)
    catalog = request.app.state.catalog
    return render(
        request,
        "admin.html",
        {
            "title": "Администрирование",
            "criteria": catalog.list_criteria(),
            "universities": catalog.list_universities(),
            "programs": catalog.list_programs(include_archived=True),
        },
    )


@router.post("/admin/criteria")
def admin_create_criterion(
    request: Request,
    code: str = Form(...),
    name: str = Form(...),
    description: str = Form(""),
    direction: str = Form("maximize"),
) -> RedirectResponse:
    require_admin(request)
    try:
        request.app.state.catalog.create_criterion(code, name, description, direction)
    except ValidationError:
        return RedirectResponse("/admin?error=1", status_code=303)
    return RedirectResponse("/admin#criteria", status_code=303)


@router.post("/admin/criteria/{criterion_id}/toggle")
def admin_toggle_criterion(
    request: Request, criterion_id: int, active: str = Form("")
) -> RedirectResponse:
    require_admin(request)
    try:
        request.app.state.catalog.set_criterion_active(criterion_id, active == "1")
    except ValidationError:
        return RedirectResponse("/admin?error=1", status_code=303)
    return RedirectResponse("/admin#criteria", status_code=303)


@router.post("/admin/criteria/{criterion_id}/delete")
def admin_delete_criterion(request: Request, criterion_id: int) -> RedirectResponse:
    require_admin(request)
    try:
        request.app.state.catalog.delete_criterion(criterion_id)
    except ValidationError:
        return RedirectResponse("/admin?error=1", status_code=303)
    return RedirectResponse("/admin#criteria", status_code=303)


@router.post("/admin/universities")
def admin_create_university(
    request: Request,
    name: str = Form(...),
    city: str = Form(""),
    rating: float = Form(0.0),
    website: str = Form(""),
) -> RedirectResponse:
    require_admin(request)
    try:
        request.app.state.catalog.create_university(name, city, rating, website)
    except ValidationError:
        return RedirectResponse("/admin?error=1", status_code=303)
    return RedirectResponse("/admin#universities", status_code=303)


@router.post("/admin/universities/{university_id}/delete")
def admin_delete_university(request: Request, university_id: int) -> RedirectResponse:
    require_admin(request)
    request.app.state.catalog.delete_university(university_id)
    return RedirectResponse("/admin#universities", status_code=303)


@router.post("/admin/programs")
def admin_create_program(
    request: Request,
    university_id: int = Form(...),
    title: str = Form(...),
    direction: str = Form(""),
    description: str = Form(""),
    curriculum: str = Form(""),
    requirements: str = Form(""),
    study_form: str = Form("очная"),
    duration_years: float = Form(2.0),
    tuition_rub: int = Form(0),
    city: str = Form(""),
    dormitory: str = Form(""),
    teachers: str = Form(""),
    career: str = Form(""),
    url: str = Form(""),
) -> RedirectResponse:
    require_admin(request)
    try:
        request.app.state.catalog.create_program(
            university_id=university_id,
            title=title,
            direction=direction,
            description=description,
            curriculum=curriculum,
            requirements=requirements,
            study_form=study_form,
            duration_years=duration_years,
            tuition_rub=tuition_rub,
            city=city,
            dormitory=dormitory == "1",
            teachers=teachers,
            career=career,
            url=url,
        )
    except (ValidationError, NotFoundError):
        return RedirectResponse("/admin?error=1", status_code=303)
    return RedirectResponse("/admin#programs", status_code=303)


@router.post("/admin/programs/{program_id}/archive")
def admin_archive_program(request: Request, program_id: int) -> RedirectResponse:
    require_admin(request)
    with suppress(NotFoundError):
        request.app.state.catalog.archive_program(program_id)
    return RedirectResponse("/admin#programs", status_code=303)


@router.post("/admin/programs/{program_id}/delete")
def admin_delete_program(request: Request, program_id: int) -> RedirectResponse:
    require_admin(request)
    request.app.state.catalog.delete_program(program_id)
    return RedirectResponse("/admin#programs", status_code=303)
