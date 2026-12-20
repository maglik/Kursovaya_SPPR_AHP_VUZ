"""Веб-страницы справочника: программы, детали, отзывы, фильтрация."""

from __future__ import annotations

from contextlib import suppress

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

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
    return_to: str = Form(""),
) -> RedirectResponse:
    require_admin(request)
    try:
        request.app.state.catalog.create_criterion(code, name, description, direction)
    except ValidationError:
        return RedirectResponse("/admin?error=1#criteria", status_code=303)
    return RedirectResponse(return_to or "/admin#criteria", status_code=303)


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


@router.get("/admin/export.csv")
def admin_export_csv(request: Request) -> Response:
    require_admin(request)
    content = request.app.state.catalog.export_programs_csv()
    return Response(
        content="\ufeff" + content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=programs.csv"},
    )


@router.post("/admin/import")
async def admin_import_csv(request: Request) -> RedirectResponse:
    require_admin(request)
    payload = await request.form()
    upload = payload.get("file")
    text: str | None = None
    if upload is not None and hasattr(upload, "read"):
        raw: bytes = await upload.read()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                text = raw.decode("cp1251")
            except UnicodeDecodeError:
                return RedirectResponse("/admin?error=encoding#programs", status_code=303)
    if not text:
        form_text = payload.get("csv_text")
        text = str(form_text) if form_text else None
    if not text:
        return RedirectResponse("/admin?error=empty#programs", status_code=303)
    try:
        stats = request.app.state.catalog.import_programs_csv(text)
    except (ValidationError, ValueError) as exc:
        from urllib.parse import quote

        return RedirectResponse(f"/admin?error={quote(str(exc))}#programs", status_code=303)
    return RedirectResponse(
        f"/admin?imported={stats['created']}&updated={stats['updated']}&skipped={stats['skipped']}#programs",
        status_code=303,
    )


@router.get("/admin/universities/{university_id}/edit", response_class=HTMLResponse)
def admin_edit_university_page(request: Request, university_id: int) -> HTMLResponse:
    require_admin(request)
    university = next(
        (
            item
            for item in request.app.state.catalog.list_universities()
            if item.id == university_id
        ),
        None,
    )
    if university is None:
        return render(request, "not_found.html", {"title": "Не найдено"}, status_code=404)
    return render(
        request,
        "admin_edit_university.html",
        {"title": "Редактирование вуза", "university": university},
    )


@router.post("/admin/universities/{university_id}")
def admin_update_university(
    request: Request,
    university_id: int,
    name: str = Form(...),
    city: str = Form(""),
    rating: float = Form(0.0),
    website: str = Form(""),
) -> RedirectResponse:
    require_admin(request)
    try:
        request.app.state.catalog.update_university(university_id, name, city, rating, website)
    except (ValidationError, NotFoundError):
        return RedirectResponse(
            f"/admin/universities/{university_id}/edit?error=1", status_code=303
        )
    return RedirectResponse("/admin?saved=1#universities", status_code=303)


@router.get("/admin/programs/{program_id}/edit", response_class=HTMLResponse)
def admin_edit_program_page(request: Request, program_id: int) -> HTMLResponse:
    require_admin(request)
    catalog = request.app.state.catalog
    try:
        program = catalog.get_program(program_id)
    except NotFoundError:
        return render(request, "not_found.html", {"title": "Не найдено"}, status_code=404)
    return render(
        request,
        "admin_edit_program.html",
        {
            "title": "Редактирование программы",
            "program": program,
            "universities": catalog.list_universities(),
        },
    )


@router.post("/admin/programs/{program_id}")
def admin_update_program(
    request: Request,
    program_id: int,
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
    archived: str = Form(""),
) -> RedirectResponse:
    require_admin(request)
    try:
        request.app.state.catalog.update_program(
            program_id,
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
            archived=archived == "1",
        )
    except (ValidationError, NotFoundError):
        return RedirectResponse(f"/admin/programs/{program_id}/edit?error=1", status_code=303)
    return RedirectResponse("/admin?saved=1#programs", status_code=303)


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
