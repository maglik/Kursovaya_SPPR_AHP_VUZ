# REST API

Базовый префикс — `/api`. Интерактивная документация OpenAPI: `/docs`, спецификация: `/openapi.json`. Аутентификация — cookie-сессия (после `POST /login`).

## Аутентификация и пользователь

| Метод | Путь | Доступ | Ответ |
|---|---|---|---|
| `POST` | `/login` (форма) | все | `303` → `/tasks`; при ошибке → `/login?error=1` |
| `POST` | `/register` (форма) | все | `303` → `/profile`; при ошибке → `/register?error=1` |
| `POST` | `/logout` | вошедшие | `303` → `/login` |
| `GET` | `/api/me` | вошедшие | `{id, username, role, name}`; без сессии — `401` |

## Справочник

| Метод | Путь | Доступ | Ответ |
|---|---|---|---|
| `GET` | `/api/programs` | все | `[{id, title, university, city, tuition_rub, study_form, rating, reviews_count}]` |
| `GET` | `/api/programs/{program_id}` | все | детали программы и отзывы; `404`, если не найдена |
| `GET` | `/api/criteria` | все | `[{code, name, direction, active}]` (только активные) |
| `GET` | `/api/health` | все | `{"status": "ok"}` |

## Задачи AHP

| Метод | Путь | Доступ | Ответ |
|---|---|---|---|
| `GET` | `/api/tasks` | вошедшие | `[{id, title, criteria_count, alternatives_count, has_result, winner}]` |
| `GET` | `/api/tasks/{task_id}/result` | владелец | `{task_id, method, is_consistent, criteria_weights, criteria_consistency, ranking: [{rank, id, name, score, contributions}]}` |
| `GET` | `/api/tasks/{task_id}/portfolio?budget_rub=…&min_programs=…&max_programs=…&mandatory=…` | владелец | `{task_id, solver, status, message, total_score, total_cost_rub, selected: [{id, name, score, cost_rub}]}` |
| `GET` | `/api/tasks/{task_id}/result` без расчёта | владелец | `409` — расчёт ещё не выполнен |
| `GET` | `/api/tasks/{task_id}/result` чужая задача | — | `404` |

Пример ответа `/api/tasks/{id}/result`:

```json
{
  "task_id": "3980d3900db745639187ca5460f2c1c2",
  "method": "normalize",
  "is_consistent": true,
  "criteria_weights": {"reputation": 0.5, "tuition": 0.3, "location": 0.2},
  "criteria_consistency": {
    "lambda_max": 3.01,
    "consistency_index": 0.005,
    "consistency_ratio": 0.0086,
    "is_consistent": true
  },
  "ranking": [
    {"rank": 1, "id": "1", "name": "Программа А", "score": 0.55,
     "contributions": {"reputation": 0.35, "tuition": 0.1, "location": 0.1}}
  ]
}
```

## Администрирование

| Метод | Путь | Доступ | Ответ |
|---|---|---|---|
| `GET` | `/api/admin/events?limit=20` | администратор | последние записи outbox-журнала `event_log`; `403` для абитуриента |
| `GET` | `/admin/export.csv` | администратор | CSV-файл программ (UTF-8 с BOM, разделитель `;`) |
| `POST` | `/admin/import` | администратор | форма multipart: `file` (CSV) или `csv_text`; `303` с итогами импорта |

## Коды ошибок

- `401` — нет активной сессии для защищённого API-метода;
- `403` — недостаточно прав (раздел администратора);
- `404` — объект не найден или принадлежит другому пользователю;
- `409` — расчёт рейтинга ещё не выполнен;
- `422` — ошибка валидации параметров запроса (стандартный ответ FastAPI).
