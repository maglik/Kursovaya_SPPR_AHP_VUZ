"""Авторизация: получение текущего пользователя из cookie-сессии."""

from __future__ import annotations

from fastapi import HTTPException, Request, status

from ahp_service.application.services.identity import IdentityService
from ahp_service.domain.identity import Roles, User


def current_user(request: Request) -> User | None:
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    identity: IdentityService = request.app.state.identity
    try:
        return identity.get_user(int(user_id))
    except Exception:  # noqa: BLE001
        return None


def require_user(request: Request) -> User:
    user = current_user(request)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_307_TEMPORARY_REDIRECT,
            headers={"Location": "/login"},
        )
    return user


def require_admin(request: Request) -> User:
    user = require_user(request)
    if user.role != Roles.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_307_TEMPORARY_REDIRECT,
            headers={"Location": "/forbidden"},
        )
    return user
