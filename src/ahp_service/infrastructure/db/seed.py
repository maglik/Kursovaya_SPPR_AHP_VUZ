"""Начальные данные: администратор, критерии, вузы и программы магистратуры."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ahp_service.domain.catalog import Criterion, MasterProgram, Review, University
from ahp_service.domain.identity import Roles
from ahp_service.infrastructure.db.models import UserRow
from ahp_service.infrastructure.security.passwords import PasswordHasher

DEFAULT_CRITERIA = [
    ("reputation", "Репутация вуза и программы", "Позиция в рейтингах, известность", "maximize", 1),
    ("tuition", "Стоимость обучения", "Стоимость за весь период обучения", "minimize", 2),
    ("location", "Локация и доступность", "Город, время в пути, общежитие", "maximize", 3),
    ("curriculum", "Содержание программы", "Учебный план, дисциплины, практика", "maximize", 4),
    (
        "reviews",
        "Отзывы студентов и выпускников",
        "Средняя оценка, качество преподавания",
        "maximize",
        5,
    ),
    ("career", "Карьерные перспективы", "Трудоустройство, связи с работодателями", "maximize", 6),
]

DEFAULT_UNIVERSITIES = [
    ("СПбГЭТУ «ЛЭТИ»", "Санкт-Петербург", 4.6, "https://etu.ru"),
    ("ИТМО", "Санкт-Петербург", 4.8, "https://itmo.ru"),
    ("СПбПУ Петра Великого", "Санкт-Петербург", 4.5, "https://spbstu.ru"),
    ("МГУ им. М.В. Ломоносова", "Москва", 4.9, "https://msu.ru"),
]


def _program_payload(
    university: str,
    title: str,
    direction: str,
    description: str,
    curriculum: str,
    requirements: str,
    study_form: str,
    duration_years: float,
    tuition_rub: int,
    city: str,
    dormitory: bool,
    teachers: str,
    career: str,
    url: str,
) -> dict[str, object]:
    return {
        "university": university,
        "title": title,
        "direction": direction,
        "description": description,
        "curriculum": curriculum,
        "requirements": requirements,
        "study_form": study_form,
        "duration_years": duration_years,
        "tuition_rub": tuition_rub,
        "city": city,
        "dormitory": dormitory,
        "teachers": teachers,
        "career": career,
        "url": url,
    }


DEFAULT_PROGRAMS: list[dict[str, object]] = [
    {
        "university": "СПбГЭТУ «ЛЭТИ»",
        "title": "Прикладная математика и информатика",
        "direction": "01.04.02",
        "description": "Магистерская программа по методам поддержки принятия решений, оптимизации и машинному обучению.",
        "curriculum": "Методы оптимизации; теория принятия решений; машинное обучение; статистика; проектная работа.",
        "requirements": "Бакалавриат по IT/математике, экзамен по математике и программированию.",
        "study_form": "очная",
        "duration_years": 2.0,
        "tuition_rub": 290000,
        "city": "Санкт-Петербург",
        "dormitory": True,
        "teachers": "д.т.н., проф. Васильев Н.В.; преподаватели кафедры ИУС",
        "career": "Аналитик данных, инженер по машинному обучению, аналитик СППР.",
        "url": "https://etu.ru",
    },
    {
        "university": "ИТМО",
        "title": "Искусственный интеллект и данные",
        "direction": "09.04.04",
        "description": "Программа по современным методам ИИ, анализу данных и продуктовой аналитике.",
        "curriculum": "Глубокое обучение; обработка естественного языка; MLOps; бизнес-аналитика.",
        "requirements": "Бакалавриат по IT, портфолио, вступительные испытания.",
        "study_form": "очная",
        "duration_years": 2.0,
        "tuition_rub": 450000,
        "city": "Санкт-Петербург",
        "dormitory": True,
        "teachers": "Преподаватели факультета ПИиКТ",
        "career": "ML-инженер, data scientist, исследователь.",
        "url": "https://itmo.ru",
    },
    {
        "university": "СПбПУ Петра Великого",
        "title": "Системный анализ и управление",
        "direction": "27.04.03",
        "description": "Подготовка специалистов по системному анализу и управлению сложными системами.",
        "curriculum": "Системный анализ; теория управления; оптимизация; имитационное моделирование.",
        "requirements": "Бакалавриат по техническим направлениям.",
        "study_form": "очная",
        "duration_years": 2.0,
        "tuition_rub": 260000,
        "city": "Санкт-Петербург",
        "dormitory": True,
        "teachers": "Преподаватели ИКНК",
        "career": "Системный аналитик, бизнес-аналитик, консультант.",
        "url": "https://spbstu.ru",
    },
    {
        "university": "МГУ им. М.В. Ломоносова",
        "title": "Исследование операций и теория принятия решений",
        "direction": "01.04.01",
        "description": "Фундаментальная подготовка по исследованию операций и принятию решений.",
        "curriculum": "Исследование операций; теория игр; многокритериальная оптимизация; численные методы.",
        "requirements": "Бакалавриат по математике/прикладной математике.",
        "study_form": "очная",
        "duration_years": 2.0,
        "tuition_rub": 390000,
        "city": "Москва",
        "dormitory": True,
        "teachers": "Преподаватели факультета ВМК",
        "career": "Исследователь, аналитик, преподаватель.",
        "url": "https://msu.ru",
    },
]

DEFAULT_REVIEWS = [
    (
        "СПбГЭТУ «ЛЭТИ»",
        "Прикладная математика и информатика",
        "Выпускник 2024",
        5,
        "Сильная математическая база и много практики по СППР.",
    ),
    (
        "ИТМО",
        "Искусственный интеллект и данные",
        "Студент 2 курса",
        5,
        "Современные курсы, много проектов и сильные партнёры.",
    ),
    (
        "СПбПУ Петра Великого",
        "Системный анализ и управление",
        "Выпускник 2023",
        4,
        "Хорошая база по системному анализу, много лабораторных.",
    ),
]


def seed_database(uow_factory, hasher: PasswordHasher) -> None:
    """Заполнить БД демонстрационными данными, если она пуста."""
    with uow_factory() as uow:
        if uow.criteria.list():
            return
        for code, name, description, direction, order in DEFAULT_CRITERIA:
            uow.criteria.add(
                Criterion(
                    code=code,
                    name=name,
                    description=description,
                    direction=direction,
                    active=True,
                    order=order,
                )
            )
        universities: dict[str, University] = {}
        for name, city, rating, website in DEFAULT_UNIVERSITIES:
            university = uow.universities.add(
                University(name=name, city=city, rating=rating, website=website)
            )
            universities[name] = university
        programs: dict[tuple[str, str], MasterProgram] = {}
        for payload in DEFAULT_PROGRAMS:
            university_name = str(payload["university"])
            title = str(payload["title"])
            program = MasterProgram(
                university_id=universities[university_name].id or 0,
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
            )
            program = uow.programs.add(program)
            programs[(university_name, title)] = program
        for university_name, title, author, rating, text in DEFAULT_REVIEWS:
            program = programs[(university_name, title)]
            uow.reviews.add(
                Review(program_id=program.id or 0, author=author, rating=rating, text=text)
            )
        uow.commit()


def ensure_users(session: Session, hasher: PasswordHasher) -> None:
    """Создать демонстрационные учётные записи администратора и абитуриента."""
    existing = session.scalars(select(UserRow)).all()
    if existing:
        return
    session.add_all(
        [
            UserRow(
                username="admin",
                password_hash=hasher.hash("admin123"),
                role=Roles.ADMIN,
                display_name="Администратор",
            ),
            UserRow(
                username="applicant",
                password_hash=hasher.hash("applicant123"),
                role=Roles.APPLICANT,
                display_name="Абитуриент",
            ),
        ]
    )
    session.commit()
