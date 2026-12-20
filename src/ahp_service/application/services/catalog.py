"""Сценарии контекста Catalog: критерии, вузы, программы, отзывы."""

from __future__ import annotations

from ahp_service.application.dto import ProgramDetail, ProgramView
from ahp_service.application.ports import UnitOfWorkFactory
from ahp_service.application.services.tasks import NotFoundError, ValidationError
from ahp_service.domain.catalog import Criterion, MasterProgram, Review, University


class CatalogService:
    """Справочник: критерии, вузы, программы магистратуры, отзывы, CSV-обмен."""

    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    # ------------------------------------------------------------------ #
    # Критерии
    # ------------------------------------------------------------------ #
    def list_criteria(self, active_only: bool = False) -> list[Criterion]:
        with self._uow_factory() as uow:
            return uow.criteria.list(active_only=active_only)

    def get_criterion(self, criterion_id: int) -> Criterion:
        with self._uow_factory() as uow:
            criterion = uow.criteria.get(criterion_id)
            if criterion is None:
                raise NotFoundError("Критерий не найден")
            return criterion

    def get_criterion_by_code(self, code: str) -> Criterion:
        with self._uow_factory() as uow:
            criterion = uow.criteria.get_by_code(code)
            if criterion is None:
                raise NotFoundError("Критерий не найден")
            return criterion

    def create_criterion(
        self,
        code: str,
        name: str,
        description: str = "",
        direction: str = "maximize",
        order: int = 0,
    ) -> Criterion:
        code = code.strip().lower().replace(" ", "_")
        if not code:
            raise ValidationError("Укажите код критерия")
        if not name.strip():
            raise ValidationError("Укажите название критерия")
        if direction not in ("maximize", "minimize"):
            raise ValidationError("Направление критерия должно быть maximize или minimize")
        with self._uow_factory() as uow:
            if uow.criteria.get_by_code(code) is not None:
                raise ValidationError(f"Критерий с кодом {code!r} уже существует")
            criterion = uow.criteria.add(
                Criterion(
                    code=code,
                    name=name.strip(),
                    description=description.strip(),
                    direction=direction,
                    active=True,
                    order=order,
                )
            )
            uow.commit()
            return criterion

    def update_criterion(
        self,
        criterion_id: int,
        name: str,
        description: str = "",
        direction: str = "maximize",
    ) -> Criterion:
        if not name.strip():
            raise ValidationError("Укажите название критерия")
        with self._uow_factory() as uow:
            criterion = uow.criteria.get(criterion_id)
            if criterion is None:
                raise NotFoundError("Критерий не найден")
            criterion.rename(name, description)
            criterion.direction = direction
            uow.criteria.save(criterion)
            uow.commit()
            return criterion

    def set_criterion_active(self, criterion_id: int, active: bool) -> Criterion:
        with self._uow_factory() as uow:
            criterion = uow.criteria.get(criterion_id)
            if criterion is None:
                raise NotFoundError("Критерий не найден")
            if not active and len(uow.criteria.list(active_only=True)) <= 1:
                raise ValidationError("Должен остаться хотя бы один активный критерий")
            criterion.active = active
            uow.criteria.save(criterion)
            uow.commit()
            return criterion

    def delete_criterion(self, criterion_id: int) -> None:
        with self._uow_factory() as uow:
            if len(uow.criteria.list(active_only=True)) <= 1:
                raise ValidationError("Нельзя удалить последний активный критерий")
            uow.criteria.delete(criterion_id)
            uow.commit()

    # ------------------------------------------------------------------ #
    # Вузы
    # ------------------------------------------------------------------ #
    def list_universities(self) -> list[University]:
        with self._uow_factory() as uow:
            return uow.universities.list()

    def create_university(
        self, name: str, city: str, rating: float = 0.0, website: str = ""
    ) -> University:
        if not name.strip():
            raise ValidationError("Укажите название вуза")
        with self._uow_factory() as uow:
            university = uow.universities.add(
                University(
                    name=name.strip(), city=city.strip(), rating=rating, website=website.strip()
                )
            )
            uow.commit()
            return university

    def update_university(
        self, university_id: int, name: str, city: str, rating: float = 0.0, website: str = ""
    ) -> University:
        if not name.strip():
            raise ValidationError("Укажите название вуза")
        with self._uow_factory() as uow:
            university = uow.universities.get(university_id)
            if university is None:
                raise NotFoundError("Вуз не найден")
            university.name = name.strip()
            university.city = city.strip()
            university.rating = rating
            university.website = website.strip()
            uow.universities.save(university)
            uow.commit()
            return university

    def delete_university(self, university_id: int) -> None:
        with self._uow_factory() as uow:
            uow.universities.delete(university_id)
            uow.commit()

    # ------------------------------------------------------------------ #
    # Программы магистратуры
    # ------------------------------------------------------------------ #
    def list_programs(self, include_archived: bool = False) -> list[ProgramView]:
        with self._uow_factory() as uow:
            programs = uow.programs.list(include_archived=include_archived)
            universities = {university.id: university for university in uow.universities.list()}
            views: list[ProgramView] = []
            for program in programs:
                university = universities.get(program.university_id)
                reviews = uow.reviews.list_by_program(program.id or 0)
                views.append(
                    ProgramView(
                        id=program.id or 0,
                        university_id=program.university_id,
                        university_name=university.name if university else "—",
                        title=program.title,
                        direction=program.direction,
                        city=program.city or (university.city if university else ""),
                        tuition_rub=program.tuition_rub,
                        study_form=program.study_form,
                        duration_years=program.duration_years,
                        dormitory=program.dormitory,
                        rating=round(sum(review.rating for review in reviews) / len(reviews), 2)
                        if reviews
                        else (university.rating if university else 0.0),
                        reviews_count=len(reviews),
                    )
                )
            return views

    def get_program(self, program_id: int) -> MasterProgram:
        with self._uow_factory() as uow:
            program = uow.programs.get(program_id)
            if program is None:
                raise NotFoundError("Программа магистратуры не найдена")
            return program

    def get_program_detail(self, program_id: int) -> ProgramDetail:
        with self._uow_factory() as uow:
            program = uow.programs.get(program_id)
            if program is None:
                raise NotFoundError("Программа магистратуры не найдена")
            university = uow.universities.get(program.university_id)
            reviews = uow.reviews.list_by_program(program_id)
            rating = (
                round(sum(review.rating for review in reviews) / len(reviews), 2)
                if reviews
                else (university.rating if university else 0.0)
            )
            return ProgramDetail(
                id=program.id or 0,
                university_id=program.university_id,
                university_name=university.name if university else "—",
                title=program.title,
                direction=program.direction,
                description=program.description,
                curriculum=program.curriculum,
                requirements=program.requirements,
                study_form=program.study_form,
                duration_years=program.duration_years,
                tuition_rub=program.tuition_rub,
                city=program.city or (university.city if university else ""),
                dormitory=program.dormitory,
                teachers=program.teachers,
                career=program.career,
                url=program.url,
                rating=rating,
                reviews=[
                    {
                        "id": review.id,
                        "author": review.author,
                        "rating": review.rating,
                        "text": review.text,
                        "created_at": review.created_at.isoformat(),
                    }
                    for review in reviews
                ],
            )

    def create_program(
        self,
        *,
        university_id: int,
        title: str,
        direction: str = "",
        description: str = "",
        curriculum: str = "",
        requirements: str = "",
        study_form: str = "очная",
        duration_years: float = 2.0,
        tuition_rub: int = 0,
        city: str = "",
        dormitory: bool = False,
        teachers: str = "",
        career: str = "",
        url: str = "",
    ) -> MasterProgram:
        if not title.strip():
            raise ValidationError("Укажите название программы")
        if tuition_rub < 0:
            raise ValidationError("Стоимость обучения не может быть отрицательной")
        if duration_years <= 0:
            raise ValidationError("Срок обучения должен быть положительным")
        with self._uow_factory() as uow:
            if uow.universities.get(university_id) is None:
                raise NotFoundError("Вуз не найден")
            program = uow.programs.add(
                MasterProgram(
                    university_id=university_id,
                    title=title.strip(),
                    direction=direction.strip(),
                    description=description.strip(),
                    curriculum=curriculum.strip(),
                    requirements=requirements.strip(),
                    study_form=study_form.strip() or "очная",
                    duration_years=duration_years,
                    tuition_rub=tuition_rub,
                    city=city.strip(),
                    dormitory=dormitory,
                    teachers=teachers.strip(),
                    career=career.strip(),
                    url=url.strip(),
                )
            )
            uow.commit()
            return program

    def update_program(self, program_id: int, **changes: object) -> MasterProgram:
        with self._uow_factory() as uow:
            program = uow.programs.get(program_id)
            if program is None:
                raise NotFoundError("Программа магистратуры не найдена")
            if "title" in changes and not str(changes["title"]).strip():
                raise ValidationError("Укажите название программы")
            if "tuition_rub" in changes:
                raw_tuition = changes["tuition_rub"]
                try:
                    tuition_value = int(str(raw_tuition))
                except ValueError as exc:
                    raise ValidationError("Некорректная стоимость обучения") from exc
                if tuition_value < 0:
                    raise ValidationError("Стоимость обучения не может быть отрицательной")
            program.update(**changes)
            uow.programs.save(program)
            uow.commit()
            return program

    def archive_program(self, program_id: int) -> MasterProgram:
        with self._uow_factory() as uow:
            program = uow.programs.get(program_id)
            if program is None:
                raise NotFoundError("Программа магистратуры не найдена")
            program.archive()
            uow.programs.save(program)
            uow.commit()
            return program

    def delete_program(self, program_id: int) -> None:
        with self._uow_factory() as uow:
            uow.programs.delete(program_id)
            uow.commit()

    # ------------------------------------------------------------------ #
    # Отзывы
    # ------------------------------------------------------------------ #
    def add_review(self, program_id: int, author: str, rating: int, text: str = "") -> Review:
        if not author.strip():
            raise ValidationError("Укажите автора отзыва")
        if not 1 <= rating <= 5:
            raise ValidationError("Оценка должна быть от 1 до 5")
        with self._uow_factory() as uow:
            if uow.programs.get(program_id) is None:
                raise NotFoundError("Программа магистратуры не найдена")
            review = uow.reviews.add(
                Review(
                    program_id=program_id, author=author.strip(), rating=rating, text=text.strip()
                )
            )
            uow.commit()
            return review

    def delete_review(self, review_id: int) -> None:
        with self._uow_factory() as uow:
            uow.reviews.delete(review_id)
            uow.commit()

    # ------------------------------------------------------------------ #
    # Экспорт / импорт справочника (CSV)
    # ------------------------------------------------------------------ #
    def export_programs_csv(self) -> str:
        """Выгрузить программы магистратуры в CSV (UTF-8, разделитель ;)."""
        import csv
        import io

        with self._uow_factory() as uow:
            programs = uow.programs.list(include_archived=True)
            universities = {u.id: u for u in uow.universities.list()}
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
        writer.writerow(
            [
                "university",
                "city",
                "title",
                "direction",
                "description",
                "curriculum",
                "requirements",
                "study_form",
                "duration_years",
                "tuition_rub",
                "program_city",
                "dormitory",
                "teachers",
                "career",
                "url",
                "archived",
            ]
        )
        for program in programs:
            university = universities.get(program.university_id)
            writer.writerow(
                [
                    university.name if university else "",
                    university.city if university else "",
                    program.title,
                    program.direction,
                    program.description,
                    program.curriculum,
                    program.requirements,
                    program.study_form,
                    program.duration_years,
                    program.tuition_rub,
                    program.city,
                    "1" if program.dormitory else "0",
                    program.teachers,
                    program.career,
                    program.url,
                    "1" if program.archived else "0",
                ]
            )
        return buffer.getvalue()

    def import_programs_csv(self, text: str) -> dict[str, int]:
        """Импортировать программы из CSV: существующие обновляются, новые создаются.

        Колонки: university, city, title, direction, description, curriculum,
        requirements, study_form, duration_years, tuition_rub, program_city,
        dormitory, teachers, career, url, archived.
        """
        import csv
        import io

        reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), delimiter=";")
        if (
            not reader.fieldnames
            or "title" not in reader.fieldnames
            or "university" not in reader.fieldnames
        ):
            raise ValidationError("CSV должен содержать колонки university и title")
        created = 0
        updated = 0
        skipped = 0
        with self._uow_factory() as uow:
            universities = {u.name.strip().lower(): u for u in uow.universities.list()}
            existing = {
                (p.university_id, p.title.strip().lower()): p
                for p in uow.programs.list(include_archived=True)
            }
            for row in reader:
                name = (row.get("university") or "").strip()
                title = (row.get("title") or "").strip()
                if not name or not title:
                    skipped += 1
                    continue
                university = universities.get(name.lower())
                if university is None:
                    university = uow.universities.add(
                        University(
                            name=name,
                            city=(row.get("city") or "").strip(),
                            rating=4.0,
                            website=(row.get("url") or "").strip(),
                        )
                    )
                    universities[name.lower()] = university
                key = (university.id or 0, title.lower())
                program = existing.get(key)
                payload = {
                    "direction": (row.get("direction") or "").strip(),
                    "description": (row.get("description") or "").strip(),
                    "curriculum": (row.get("curriculum") or "").strip(),
                    "requirements": (row.get("requirements") or "").strip(),
                    "study_form": (row.get("study_form") or "очная").strip(),
                    "duration_years": float((row.get("duration_years") or "2").replace(",", ".")),
                    "tuition_rub": int(float((row.get("tuition_rub") or "0").replace(",", "."))),
                    "city": (row.get("program_city") or row.get("city") or "").strip(),
                    "dormitory": (row.get("dormitory") or "0").strip() in ("1", "true", "да"),
                    "teachers": (row.get("teachers") or "").strip(),
                    "career": (row.get("career") or "").strip(),
                    "url": (row.get("url") or "").strip(),
                    "archived": (row.get("archived") or "0").strip() in ("1", "true", "да"),
                }
                if program is None:
                    program = MasterProgram(
                        university_id=university.id or 0,
                        title=title,
                        direction=str(payload["direction"]),
                        description=str(payload["description"]),
                        curriculum=str(payload["curriculum"]),
                        requirements=str(payload["requirements"]),
                        study_form=str(payload["study_form"]),
                        duration_years=float(str(payload["duration_years"])),
                        tuition_rub=int(str(payload["tuition_rub"])),
                        city=str(payload["city"]),
                        dormitory=bool(payload["dormitory"]),
                        teachers=str(payload["teachers"]),
                        career=str(payload["career"]),
                        url=str(payload["url"]),
                        archived=bool(payload["archived"]),
                    )
                    program = uow.programs.add(program)
                    existing[key] = program
                    created += 1
                else:
                    program.update(**payload)
                    uow.programs.save(program)
                    updated += 1
            uow.commit()
        return {"created": created, "updated": updated, "skipped": skipped}
