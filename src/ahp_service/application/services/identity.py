"""Сценарии контекста Identity: регистрация, вход, профиль."""

from __future__ import annotations

from ahp_service.application.ports import PasswordHasher, UnitOfWorkFactory
from ahp_service.application.services.tasks import NotFoundError, ValidationError
from ahp_service.domain.identity import ApplicantProfile, Roles, User


class IdentityService:
    """Регистрация, аутентификация, роли и профиль абитуриента."""

    def __init__(self, uow_factory: UnitOfWorkFactory, hasher: PasswordHasher) -> None:
        self._uow_factory = uow_factory
        self._hasher = hasher

    def register(
        self, username: str, password: str, display_name: str = "", role: str = Roles.APPLICANT
    ) -> User:
        username = username.strip().lower()
        if len(username) < 3:
            raise ValidationError("Имя пользователя должно содержать не менее 3 символов")
        if len(password) < 6:
            raise ValidationError("Пароль должен содержать не менее 6 символов")
        if role not in Roles.ALL:
            raise ValidationError("Недопустимая роль")
        with self._uow_factory() as uow:
            if uow.users.get_by_username(username) is not None:
                raise ValidationError("Пользователь с таким именем уже существует")
            user = User(
                username=username,
                password_hash=self._hasher.hash(password),
                role=role,
                display_name=display_name.strip() or username,
            )
            user = uow.users.add(user)
            uow.commit()
            return user

    def authenticate(self, username: str, password: str) -> User | None:
        with self._uow_factory() as uow:
            user = uow.users.get_by_username(username.strip().lower())
            if user is None or not self._hasher.verify(password, user.password_hash):
                return None
            return user

    def get_user(self, user_id: int) -> User:
        with self._uow_factory() as uow:
            user = uow.users.get(user_id)
            if user is None:
                raise NotFoundError("Пользователь не найден")
            return user

    def list_users(self) -> list[User]:
        with self._uow_factory() as uow:
            return uow.users.list_all()

    def update_user_role(self, user_id: int, role: str) -> User:
        if role not in Roles.ALL:
            raise ValidationError("Недопустимая роль")
        with self._uow_factory() as uow:
            user = uow.users.get(user_id)
            if user is None:
                raise NotFoundError("Пользователь не найден")
            user.role = role
            uow.users.save(user)
            uow.commit()
            return user

    def delete_user(self, user_id: int) -> None:
        with self._uow_factory() as uow:
            uow.users.delete(user_id)
            uow.commit()

    # ------------------------------------------------------------------ #
    # Профиль
    # ------------------------------------------------------------------ #
    def get_profile(self, user_id: int) -> ApplicantProfile:
        with self._uow_factory() as uow:
            profile = uow.profiles.get_by_user(user_id)
            return profile or ApplicantProfile(user_id=user_id)

    def save_profile(
        self,
        user_id: int,
        *,
        education: str,
        preferred_directions: str,
        preferred_city: str,
        budget_rub: int,
        study_form: str,
        priority_criteria: str,
    ) -> ApplicantProfile:
        with self._uow_factory() as uow:
            profile = uow.profiles.get_by_user(user_id) or ApplicantProfile(user_id=user_id)
            try:
                profile.update(
                    education=education,
                    preferred_directions=preferred_directions,
                    preferred_city=preferred_city,
                    budget_rub=budget_rub,
                    study_form=study_form,
                    priority_criteria=priority_criteria,
                )
            except ValueError as exc:
                raise ValidationError(str(exc)) from exc
            profile = uow.profiles.save(profile)
            uow.commit()
            return profile
