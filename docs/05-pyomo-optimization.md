# Оптимизация портфеля программ (Pyomo / MILO)

Дополнительный аналитический модуль, связывающий метод анализа иерархий (AHP) с математической оптимизацией в стиле учебных лекций и ноутбуков курса.

## 1. Постановка задачи

После расчёта рейтинга AHP каждая программа магистратуры \(i \in P\) имеет глобальный приоритет \(g_i = (Vw)_i\) и стоимость обучения \(c_i\). Требуется выбрать подмножество программ (портфель), максимизирующее суммарный AHP-приоритет при ограничениях:

- бюджет: \(\sum_{i \in P} c_i x_i \le B\);
- число программ: \(k_{\min} \le \sum_{i \in P} x_i \le k_{\max}\);
- обязательные программы: \(x_i = 1\) для \(i \in M\);
- бинарность: \(x_i \in \{0, 1\}\).

Это задача смешанно-целочисленного линейного программирования (MILO):

\[
\max \sum_{i \in P} g_i x_i \quad \text{при} \quad
\sum_{i \in P} c_i x_i \le B,\quad
k_{\min} \le \sum_{i \in P} x_i \le k_{\max},\quad
x_i = 1\ (i \in M),\quad
x_i \in \{0,1\}.
\]

## 2. Реализация на Pyomo

`src/ahp_service/infrastructure/optimization/pyomo_solver.py`:

```python
model = pyo.ConcreteModel("AHP portfolio selection")
model.PROGRAMS = pyo.Set(initialize=[item.id for item in items])
model.x = pyo.Var(model.PROGRAMS, domain=pyo.Binary)

@model.Objective(sense=pyo.maximize)
def total_score(m):
    return sum(score[i] * m.x[i] for i in m.PROGRAMS)

@model.Constraint()
def budget(m):
    return sum(cost[i] * m.x[i] for i in m.PROGRAMS) <= constraints.budget_rub

@model.Constraint()
def min_count(m):
    return sum(m.x[i] for i in m.PROGRAMS) >= constraints.min_programs

@model.Constraint()
def max_count(m):
    return sum(m.x[i] for i in m.PROGRAMS) <= constraints.max_programs

solver = pyo.SolverFactory("appsi_highs")
results = solver.solve(model)
```

Стиль полностью повторяет ноутбуки курса: `pyo.ConcreteModel`, `pyo.Set`, `pyo.Var(..., domain=pyo.Binary)`, декораторы `@m.Objective`, `@m.Constraint`, `pyo.SolverFactory("appsi_highs")`, `pyo.value(...)`.

## 3. Архитектура (DDD)

| Слой | Компонент | Назначение |
|---|---|---|
| `domain/optimization/entities.py` | `ProgramOption`, `PortfolioConstraints`, `SelectedProgram`, `PortfolioSolution` | объекты-значения и инварианты задачи |
| `domain/optimization/events.py` | `PortfolioSolved` | доменное событие (пишется в `event_log`) |
| `domain/optimization/solver.py` | `PortfolioSolver` | порт решателя (Protocol) |
| `domain/optimization/reference.py` | `BruteForcePortfolioSolver` | эталонный точный перебор подмножеств |
| `infrastructure/optimization/pyomo_solver.py` | `PyomoPortfolioSolver` | реализация порта на Pyomo + HiGHS |
| `application/services/portfolio.py` | `PortfolioService` | сценарий: взять AHP-оценки, решить MILO, записать событие |
| `presentation/web/tasks.py` | `/tasks/{id}/portfolio` | страница с формой и результатом |
| `presentation/api/__init__.py` | `GET /api/tasks/{id}/portfolio` | JSON-ответ |

Домен по-прежнему не импортирует Pyomo: при недоступности решателя `PortfolioService` автоматически использует точный перебор `BruteForcePortfolioSolver`.

## 4. Использование

1. Войдите как `applicant` и создайте/рассчитайте задачу AHP (`/tasks/new` → сравнения → «Рассчитать рейтинг»).
2. На странице рейтинга нажмите **«Оптимизация портфеля (Pyomo)»**.
3. Задайте бюджет, минимум/максимум программ и при необходимости обязательные программы → «Решить задачу оптимизации».
4. Сервис покажет оптимальный портфель, суммарный AHP-приоритет и стоимость; под таблицей — метод решения (`pyomo` или `brute_force`).

API: `GET /api/tasks/{task_id}/portfolio?budget_rub=600000&min_programs=1&max_programs=3&mandatory=1`.

Пример ответа:

```json
{
  "task_id": "…",
  "solver": "pyomo",
  "status": "optimal",
  "message": "",
  "total_score": 0.6083,
  "total_cost_rub": 680000,
  "selected": [
    {"id": "1", "name": "Прикладная математика и информатика", "score": 0.3704, "cost_rub": 290000},
    {"id": "4", "name": "Исследование операций и теория принятия решений", "score": 0.2379, "cost_rub": 390000}
  ]
}
```

## 5. Проверка

- `tests/unit/test_portfolio_optimization.py` — эталонный перебор и Pyomo: совпадение оптимума, обязательные программы, точное число программ, недопустимость (infeasible), пустой список опций.
- `tests/e2e/test_portfolio.py` — страница, API, событие `PortfolioSolved` в журнале.

## 6. Соответствие материалам курса

| Материал | Что использовано |
|---|---|
| Лекция «Метод анализа иерархий» | шкала Саати, нормировка столбцов, λmax, ИС/ОС, \(g=Vw\) |
| Книга Papathanasiou & Ploskas, гл. 5 | нормировка столбцов, собственный вектор, геометрическое среднее, CR ≤ 0.1 |
| Презентации «Линейная оптимизация. Pyomo», «Целочисленное программирование», ноутбуки `01`–`05` | `pyo.ConcreteModel`, `pyo.Var(domain=pyo.Binary)`, `@Objective`, `@Constraint`, `SolverFactory("appsi_highs")`, `pyo.value` |
