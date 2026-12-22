"""Быстрая демонстрация на защите: готовые задачи AHP, история, сценарии и портфели.

Вызывается флагом ``python -m ahp_service --demo`` (его использует ``start.bat``),
чтобы не заполнять десятки пар сравнений вручную во время показа. После входа под
``applicant`` в списке задач уже есть две рассчитанные задачи:

* «Выбор магистратуры 2027» — 3 критерия (TC-07/TC-08), три снимка истории,
  сценарий «Поступление 2027» и портфели из TC-13;
* «Выбор магистратуры 2027 (8 критериев)» — полный набор из 8 критериев (TC-20),
  матрица критериев 8×8 и восемь матриц альтернатив 4×4, три снимка истории,
  сценарий «Полный выбор — 8 критериев» и портфели по 8-критериальным оценкам.
"""

from __future__ import annotations

from ahp_service.application.services.catalog import CatalogService
from ahp_service.application.services.identity import IdentityService
from ahp_service.application.services.portfolio import PortfolioService
from ahp_service.application.services.tasks import TaskService

PortfolioCase = tuple[int, int, int, tuple[str, ...]]
Judgements = tuple[tuple[int, int, str], ...]

DEMO_USERNAME = "applicant"
DEMO_PASSWORD = "applicant123"
DEMO_TITLE = "Выбор магистратуры 2027"
DEMO_SCENARIO_NAME = "Поступление 2027"
DEMO_CRITERIA = ("reputation", "tuition", "location")
DEMO_PROGRAM_IDS = (1, 2, 3, 4)

# TC-07: суждения по критериям (репутация, стоимость, локация).
DEMO_CRITERIA_JUDGEMENTS: tuple[tuple[int, int, str], ...] = (
    (0, 1, "3"),
    (0, 2, "2"),
    (1, 2, "1/2"),
)

# TC-08: суждения по программам 1..4 (ЛЭТИ, ИТМО, СПбПУ, МГУ).
DEMO_ALTERNATIVE_JUDGEMENTS: dict[str, tuple[tuple[int, int, str], ...]] = {
    "reputation": ((0, 1, "2"), (0, 2, "3"), (0, 3, "4"), (1, 2, "2"), (1, 3, "3"), (2, 3, "2")),
    "tuition": ((0, 1, "2"), (0, 2, "1/2"), (0, 3, "2"), (1, 2, "1/3"), (1, 3, "1"), (2, 3, "3")),
    "location": ((0, 1, "1"), (0, 2, "2"), (0, 3, "3"), (1, 2, "2"), (1, 3, "3"), (2, 3, "2")),
}

# TC-13: наборы ограничений для портфеля (бюджет, мин. программ, макс. программ, обязательные).
DEMO_PORTFOLIO_CASES: tuple[tuple[int, int, int, tuple[str, ...]], ...] = (
    (700_000, 1, 2, ()),
    (800_000, 1, 3, ()),
    (700_000, 1, 2, ("2",)),
)

# TC-20: полный выбор по всем 8 критериям.
DEMO_FULL_TITLE = "Выбор магистратуры 2027 (8 критериев)"
DEMO_FULL_SCENARIO_NAME = "Полный выбор — 8 критериев"
DEMO_FULL_CRITERIA = (
    "reputation",
    "tuition",
    "location",
    "curriculum",
    "reviews",
    "career",
    "scholarships",
    "international",
)

# Верхний треугольник матрицы критериев 8×8 (порядок как в DEMO_FULL_CRITERIA).
DEMO_FULL_CRITERIA_JUDGEMENTS: tuple[tuple[int, int, str], ...] = (
    (0, 1, "2"),
    (0, 2, "3"),
    (0, 3, "2"),
    (0, 4, "3"),
    (0, 5, "2"),
    (0, 6, "3"),
    (0, 7, "3"),
    (1, 2, "2"),
    (1, 3, "1/2"),
    (1, 4, "2"),
    (1, 5, "1/2"),
    (1, 6, "2"),
    (1, 7, "2"),
    (2, 3, "1/3"),
    (2, 4, "1"),
    (2, 5, "1/3"),
    (2, 6, "1"),
    (2, 7, "1"),
    (3, 4, "2"),
    (3, 5, "1"),
    (3, 6, "2"),
    (3, 7, "2"),
    (4, 5, "1/2"),
    (4, 6, "1"),
    (4, 7, "1"),
    (5, 6, "2"),
    (5, 7, "2"),
    (6, 7, "1"),
)

# Верхние треугольники восьми матриц альтернатив 4×4 (программы 1..4).
DEMO_FULL_ALTERNATIVE_JUDGEMENTS: dict[str, Judgements] = {
    "reputation": (
        (0, 1, "1/2"), (0, 2, "2"), (0, 3, "1/2"), (1, 2, "3"), (1, 3, "1"), (2, 3, "1/3")
    ),
    "tuition": ((0, 1, "2"), (0, 2, "1/2"), (0, 3, "2"), (1, 2, "1/3"), (1, 3, "1"), (2, 3, "3")),
    "location": ((0, 1, "1"), (0, 2, "1"), (0, 3, "3"), (1, 2, "1"), (1, 3, "3"), (2, 3, "3")),
    "curriculum": (
        (0, 1, "1"), (0, 2, "2"), (0, 3, "1"), (1, 2, "2"), (1, 3, "1/2"), (2, 3, "1/2")
    ),
    "reviews": ((0, 1, "1"), (0, 2, "2"), (0, 3, "3"), (1, 2, "2"), (1, 3, "3"), (2, 3, "2")),
    "career": ((0, 1, "1/2"), (0, 2, "2"), (0, 3, "2"), (1, 2, "2"), (1, 3, "2"), (2, 3, "1")),
    "scholarships": (
        (0, 1, "2"), (0, 2, "1"), (0, 3, "1"), (1, 2, "1/2"), (1, 3, "1/2"), (2, 3, "1")
    ),
    "international": (
        (0, 1, "1/2"), (0, 2, "2"), (0, 3, "1/2"), (1, 2, "3"), (1, 3, "2"), (2, 3, "1/2")
    ),
}

# TC-20: портфели по глобальным приоритетам задачи с 8 критериями.
DEMO_FULL_PORTFOLIO_CASES: tuple[tuple[int, int, int, tuple[str, ...]], ...] = (
    (700_000, 1, 2, ()),
    (800_000, 1, 3, ()),
    (700_000, 1, 2, ("2",)),
    (600_000, 1, 3, ()),
)

# Сначала альтернативные методы, затем нормировка столбцов — она остаётся текущим результатом.
DEMO_METHODS = ("eigenvector", "geometric", "normalize")


def seed_demo(
    identity: IdentityService,
    catalog: CatalogService,
    tasks: TaskService,
    portfolio: PortfolioService,
) -> str:
    """Подготовить готовые демо-задачи и вернуть идентификатор базовой задачи.

    Создаёт от имени ``applicant`` две рассчитанные задачи:

    * «Выбор магистратуры 2027» (3 критерия, TC-07/TC-08, сценарий
      «Поступление 2027», портфели TC-13);
    * «Выбор магистратуры 2027 (8 критериев)» (все 8 критериев, TC-20, сценарий
      «Полный выбор — 8 критериев», портфели по 8-критериальным оценкам).

    Повторный вызов идемпотентен: уже созданные рассчитанные задачи не
    дублируются, возвращается идентификатор базовой задачи.
    """
    user = identity.authenticate(DEMO_USERNAME, DEMO_PASSWORD)
    if user is None:
        raise RuntimeError("Демо-пользователь applicant не найден")
    owner_id = str(user.id)

    base_id = _ensure_demo_task(
        owner_id,
        catalog,
        tasks,
        portfolio,
        title=DEMO_TITLE,
        criteria=DEMO_CRITERIA,
        criteria_judgements=DEMO_CRITERIA_JUDGEMENTS,
        alternative_judgements=DEMO_ALTERNATIVE_JUDGEMENTS,
        scenario_name=DEMO_SCENARIO_NAME,
        portfolio_cases=DEMO_PORTFOLIO_CASES,
    )
    _ensure_demo_task(
        owner_id,
        catalog,
        tasks,
        portfolio,
        title=DEMO_FULL_TITLE,
        criteria=DEMO_FULL_CRITERIA,
        criteria_judgements=DEMO_FULL_CRITERIA_JUDGEMENTS,
        alternative_judgements=DEMO_FULL_ALTERNATIVE_JUDGEMENTS,
        scenario_name=DEMO_FULL_SCENARIO_NAME,
        portfolio_cases=DEMO_FULL_PORTFOLIO_CASES,
    )
    return base_id


def _ensure_demo_task(
    owner_id: str,
    catalog: CatalogService,
    tasks: TaskService,
    portfolio: PortfolioService,
    *,
    title: str,
    criteria: tuple[str, ...],
    criteria_judgements: Judgements,
    alternative_judgements: dict[str, Judgements],
    scenario_name: str,
    portfolio_cases: tuple[PortfolioCase, ...],
) -> str:
    for summary in tasks.list_tasks(owner_id):
        if summary.title == title and summary.has_result:
            return summary.id

    programs = {program.id: program.title for program in catalog.list_programs()}
    alternatives = [
        (str(program_id), programs[program_id])
        for program_id in DEMO_PROGRAM_IDS
        if program_id in programs
    ]
    if len(alternatives) < 2:
        raise RuntimeError("В справочнике недостаточно демо-программ")

    task = tasks.create_task(owner_id, title, list(criteria), alternatives)
    for i, j, value in criteria_judgements:
        tasks.set_criteria_judgement(owner_id, task.id, i, j, value)
    for criterion, judgements in alternative_judgements.items():
        for i, j, value in judgements:
            tasks.set_alternative_judgement(owner_id, task.id, criterion, i, j, value)
    for method in DEMO_METHODS:
        tasks.calculate(owner_id, task.id, method)
    tasks.save_scenario(owner_id, task.id, scenario_name)
    for budget_rub, min_programs, max_programs, mandatory_ids in portfolio_cases:
        portfolio.solve(
            owner_id,
            task.id,
            budget_rub=budget_rub,
            min_programs=min_programs,
            max_programs=max_programs,
            mandatory_ids=list(mandatory_ids),
        )
    return task.id
