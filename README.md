# Курсовая работа по СППР — AHP: выбор вуза и программы магистратуры

Веб-сервис поддержки принятия решений при выборе вуза и образовательной программы магистратуры на основе **метода анализа иерархий (AHP, Analytic Hierarchy Process)** Т. Саати.

## Возможности

- Регистрация и вход (cookie-сессия), профиль абитуриента: образование, направления, город, бюджет, форма обучения, приоритетные критерии.
- Справочник вузов и программ магистратуры: поиск, фильтрация (город, стоимость, форма, общежитие), подробная карточка, отзывы.
- Сравнение нескольких программ side-by-side.
- Задачи выбора AHP: попарные сравнения критериев и альтернатив по шкале Саати 1–9 (обратные значения автозаполняются), три метода расчёта приоритетов (нормировка столбцов, собственный вектор, геометрическое среднее), проверка согласованности (ИС, ОС ≤ 0,1), индикаторы согласованности прямо на странице сравнений.
- Рейтинг программ: глобальные приоритеты \(g = Vw\), вклад критериев, столбчатая диаграмма, сортировка по месту, названию, приоритету или вкладу критерия.
- **История расчётов**: каждый расчёт сохраняется как снимок (метод, матрицы, веса, рейтинг, согласованность) и доступен для просмотра.
- **Сценарии выбора**: сохранение именованных сценариев со ссылкой на задачу, список и удаление.
- **Оптимизация портфеля (Pyomo / MILO)**: по AHP-оценкам выбирается подмножество программ, максимизирующее суммарный приоритет при ограничениях на бюджет, число программ и обязательные альтернативы (`/tasks/{id}/portfolio`, `GET /api/tasks/{id}/portfolio`).
- Администрирование: критерии, вузы и программы (добавление, **редактирование**, архивирование, удаление), отзывы, **экспорт/импорт справочника в CSV**, журнал доменных событий.
- REST API (`/docs` — OpenAPI).
- Миграции схемы БД через Alembic.

## Стек

Python 3.12+, FastAPI, Uvicorn, Jinja2, Pydantic v2, SQLAlchemy 2.0 + SQLite (PostgreSQL через `DATABASE_URL`), Alembic, `pwdlib[argon2]`, Pyomo + HiGHS, pytest + pytest-cov, ruff, mypy. Архитектура — DDD + событийная модель (доменные события, Unit of Work, outbox-журнал, in-process шина).

## Запуск

### В один клик

- **Windows:** дважды щёлкните `start.bat` — скрипт сам найдёт Python, создаст `.venv`,
  установит зависимости, запустит сервис и откроет браузер. Если порт 8000 занят,
  будет выбран свободный порт рядом.

### Вручную

```powershell
python -m pip install -e ".[dev]"
python -m ahp_service
```

Откройте `http://127.0.0.1:8000`. База `app_data/ahp.db` создаётся при первом запуске и заполняется демо-данными.

Параметры командной строки: `--host`, `--port`, `--auto-port` (выбрать свободный порт, если занят),
`--open` (открыть браузер), `--database-url`, `--url-file` (записать фактический URL в файл).

Демо-учётные записи:

| Роль | Логин | Пароль |
|---|---|---|
| Абитуриент | `applicant` | `applicant123` |
| Администратор | `admin` | `admin123` |

Переменные окружения: `DATABASE_URL` (по умолчанию `sqlite:///./app_data/ahp.db`), `HOST`, `PORT`.

### Миграции Alembic

```powershell
python -m alembic upgrade head
python -m alembic downgrade base
```

Начальная миграция `migrations/versions/0001_initial.py` создаёт все таблицы, включая `ranking_snapshots`; `alembic check` подтверждает совпадение моделей и миграций.

## Проверки

```powershell
python -m pytest --cov=ahp_service --cov-report=term
python -m ruff check src tests migrations
python -m mypy
```

- Тесты: 123 passed; покрытие — **92 %** (порог 85 % задан в `pyproject.toml`).
- `mypy`: 0 ошибок в 63 файлах.
- `ruff`: чисто.

## Документация (Docs as Code)

Сайт документации собирается из Markdown-файлов в `docs/` и docstrings исходного кода через **MkDocs + Material + mkdocstrings** (конфигурация `mkdocs.yml`).

```powershell
python -m pip install -e ".[docs]"
python -m mkdocs serve          # локальный просмотр: http://127.0.0.1:8000
python -m mkdocs build --strict # сборка сайта в site/
```

- [Постановка задачи](docs/01-postanovka-zadachi.md)
- [Архитектура](docs/02-arhitektura.md)
- [Руководство пользователя](docs/03-rukovodstvo-polzovatelya.md)
- [Тест-кейсы для демонстрации на защите](docs/06-demo-test-cases.md)
- [REST API](docs/04-api.md)
- [Оптимизация портфеля (Pyomo / MILO)](docs/05-pyomo-optimization.md)
- [Справочник API (автосборка из docstrings)](docs/reference/index.md)
- [ADR 0001. Стек](docs/adr/0001-stack.md)
- [ADR 0002. DDD и событийная архитектура](docs/adr/0002-ddd-event-architecture.md)
- [ADR 0003. Pyomo-оптимизация](docs/adr/0003-pyomo-optimization.md)

CI-пайплайн `.github/workflows/docs.yml` собирает сайт с `--strict` на каждый push/PR и публикует его на GitHub Pages (`https://maglik.github.io/Kursovaya_SPPR_AHP_VUZ/`).

## Структура

```
src/ahp_service/
├── domain/          # ядро AHP, контексты Catalog, Identity, Decision, Optimization (без внешних зависимостей)
├── application/     # порты, DTO, сценарии, обработчики событий
├── infrastructure/  # SQLAlchemy-репозитории, UnitOfWork, outbox, шина, пароли, сиды, Pyomo-решатель
└── presentation/    # FastAPI-роутеры, REST API, Jinja2-шаблоны, статика
migrations/          # Alembic: окружение и миграции
tests/
├── unit/            # домен AHP, изоляция домена, MILO-модель портфеля
├── integration/     # репозитории, UoW, события, сервисы, миграции
└── e2e/             # HTTP-сценарии, API, оптимизация портфеля
```
