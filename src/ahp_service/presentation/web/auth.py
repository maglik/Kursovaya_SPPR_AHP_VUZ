"""Веб-страницы аутентификации и профиля."""

from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from ahp_service.application.services.tasks import ValidationError
from ahp_service.presentation.deps import current_user, require_user
from ahp_service.presentation.templating import render

router = APIRouter(tags=["web-auth"])


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, error: str | None = None) -> HTMLResponse:
    if current_user(request) is not None:
        return RedirectResponse("/tasks", status_code=303)
    return render(request, "login.html", {"title": "Вход", "error": error})


@router.post("/login")
async def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
) -> RedirectResponse:
    identity = request.app.state.identity
    user = identity.authenticate(username, password)
    if user is None:
        return RedirectResponse("/login?error=1", status_code=303)
    request.session["user_id"] = user.id
    return RedirectResponse("/tasks", status_code=303)


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request, error: str | None = None) -> HTMLResponse:
    return render(request, "register.html", {"title": "Регистрация", "error": error})


@router.post("/register")
async def register(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    display_name: str = Form(""),
) -> RedirectResponse:
    identity = request.app.state.identity
    try:
        user = identity.register(username, password, display_name)
    except ValidationError:
        return RedirectResponse("/register?error=1", status_code=303)
    request.session["user_id"] = user.id
    return RedirectResponse("/profile", status_code=303)


@router.post("/logout")
def logout(request: Request) -> RedirectResponse:
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


@router.get("/forbidden", response_class=HTMLResponse)
def forbidden(request: Request) -> HTMLResponse:
    return render(request, "forbidden.html", {"title": "Доступ запрещён"}, status_code=403)


@router.get("/profile", response_class=HTMLResponse)
def profile_page(
    request: Request, saved: str | None = None, error: str | None = None
) -> HTMLResponse:
    user = require_user(request)
    identity, catalog, _ = (
        request.app.state.identity,
        request.app.state.catalog,
        request.app.state.tasks,
    )
    profile = identity.get_profile(user.id or 0)
    criteria = catalog.list_criteria(active_only=True)
    return render(
        request,
        "profile.html",
        {
            "title": "Профиль абитуриента",
            "profile": profile,
            "criteria": criteria,
            "saved": saved,
            "error": error,
        },
    )


@router.post("/profile")
def save_profile(
    request: Request,
    education: str = Form(""),
    preferred_directions: str = Form(""),
    preferred_city: str = Form(""),
    budget_rub: str = Form("0"),
    study_form: str = Form("любая"),
    priority_criteria: list[str] = Form(default=[]),
) -> RedirectResponse:
    user = require_user(request)
    identity = request.app.state.identity
    try:
        budget = int(budget_rub or "0")
    except ValueError:
        budget = -1
    try:
        identity.save_profile(
            user.id or 0,
            education=education,
            preferred_directions=preferred_directions,
            preferred_city=preferred_city,
            budget_rub=budget,
            study_form=study_form,
            priority_criteria=",".join(priority_criteria),
        )
    except ValidationError as exc:
        return RedirectResponse(f"/profile?error={quote(str(exc))}", status_code=303)
    return RedirectResponse("/profile?saved=1", status_code=303)
