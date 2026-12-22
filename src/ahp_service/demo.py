"""Быстрая демонстрация на защите: готовая задача AHP, история, сценарий и портфель.

Вызывается флагом ``python -m ahp_service --demo`` (его использует ``start.bat``),
чтобы не заполнять 18 пар сравнений вручную во время показа: после входа под
``applicant`` в списке задач уже есть рассчитанная задача «Выбор магистратуры 2027»
с матрицами по TC-07/TC-08, тремя снимками истории, сценарием «Поступление 2027»
и решёнными задачами портфеля из TC-13.
"""

from __future__ import annotations

from ahp_service.application.services.catalog import CatalogService
from ahp_service.application.services.identity import IdentityService
from ahp_service.application.services.portfolio import PortfolioService
from ahp_service.application.services.tasks import TaskService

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

# Сначала альтернативные методы, затем нормировка столбцов — она остаётся текущим результатом.
DEMO_METHODS = ("eigenvector", "geometric", "normalize")

# TC-13: наборы ограничений для портфеля (бюджет, мин. программ, макс. программ, обязательные).
DEMO_PORTFOLIO_CASES: tuple[tuple[int, int, int, tuple[str, ...]], ...] = (
    (700_000, 1, 2, ()),
    (800_000, 1, 3, ()),
    (700_000, 1, 2, ("2",)),
)


def seed_demo(
    identity: IdentityService,
    catalog: CatalogService,
    tasks: TaskService,
    portfolio: PortfolioService,
) -> str:
    """Подготовить готовую демо-задачу и вернуть её идентификатор.

    Создаёт от имени ``applicant`` задачу «Выбор магистратуры 2027» с критериями
    «репутация / стоимость / локация» и программами 1–4, заполняет матрицы по
    TC-07 и TC-08, считает рейтинг тремя методами (текущий — нормировка
    столбцов), сохраняет сценарий «Поступление 2027» и решает три задачи
    портфеля из TC-13.

    Повторный вызов идемпотентен: если рассчитанная задача с таким названием уже
    есть у пользователя, возвращается её идентификатор без дублирования данных.
    """
    user = identity.authenticate(DEMO_USERNAME, DEMO_PASSWORD)
    if user is None:
        raise RuntimeError("Демо-пользователь applicant не найден")
    owner_id = str(user.id)

    for summary in tasks.list_tasks(owner_id):
        if summary.title == DEMO_TITLE and summary.has_result:
            return summary.id

    programs = {program.id: program.title for program in catalog.list_programs()}
    alternatives = [
        (str(program_id), programs[program_id])
        for program_id in DEMO_PROGRAM_IDS
        if program_id in programs
    ]
    if len(alternatives) < 2:
        raise RuntimeError("В справочнике недостаточно демо-программ")

    task = tasks.create_task(owner_id, DEMO_TITLE, list(DEMO_CRITERIA), alternatives)
    for i, j, value in DEMO_CRITERIA_JUDGEMENTS:
        tasks.set_criteria_judgement(owner_id, task.id, i, j, value)
    for criterion, judgements in DEMO_ALTERNATIVE_JUDGEMENTS.items():
        for i, j, value in judgements:
            tasks.set_alternative_judgement(owner_id, task.id, criterion, i, j, value)
    for method in DEMO_METHODS:
        tasks.calculate(owner_id, task.id, method)
    tasks.save_scenario(owner_id, task.id, DEMO_SCENARIO_NAME)
    for budget_rub, min_programs, max_programs, mandatory_ids in DEMO_PORTFOLIO_CASES:
        portfolio.solve(
            owner_id,
            task.id,
            budget_rub=budget_rub,
            min_programs=min_programs,
            max_programs=max_programs,
            mandatory_ids=list(mandatory_ids),
        )
    return task.id
