"""Веб-роутер: объединение всех HTML-разделов."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from ahp_service.presentation.deps import current_user
from ahp_service.presentation.templating import render
from ahp_service.presentation.web import auth, catalog, tasks

router = APIRouter()
router.include_router(auth.router)
router.include_router(catalog.router)
router.include_router(tasks.router)


@router.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return render(
        request,
        "index.html",
        {"title": "Выбор программы магистратуры", "user": current_user(request)},
    )
