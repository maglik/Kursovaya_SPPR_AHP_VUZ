"""E2E-тесты веб-интерфейса и REST API (TestClient)."""

from __future__ import annotations

import re
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from ahp_service.presentation.app import create_app


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    database_path = tmp_path / f"e2e_{uuid4().hex}.sqlite3"
    app = create_app(database_url=f"sqlite:///{database_path.as_posix()}", secret_key="test-secret")
    with TestClient(app) as test_client:
        yield test_client
    app.state.uow_factory.close()


def _login(client: TestClient, username: str, password: str) -> None:
    response = client.post(
        "/login", data={"username": username, "password": password}, follow_redirects=False
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/tasks"


def test_public_pages(client: TestClient) -> None:
    assert client.get("/").status_code == 200
    assert client.get("/programs").status_code == 200
    assert client.get("/login").status_code == 200
    assert client.get("/register").status_code == 200
    detail = client.get("/programs/1")
    assert detail.status_code == 200
    assert "Отзывы" in detail.text


def test_katex_assets_served_and_wired(client: TestClient) -> None:
    index = client.get("/")
    assert index.status_code == 200
    assert "/static/vendor/katex/katex.min.css" in index.text
    assert "/static/vendor/katex/katex.min.js" in index.text
    assert "/static/vendor/katex/auto-render.min.js" in index.text
    assert "renderMathInElement" in index.text
    assert "\\(" in index.text  # формулы в разметке страницы
    for asset in [
        "/static/vendor/katex/katex.min.css",
        "/static/vendor/katex/katex.min.js",
        "/static/vendor/katex/auto-render.min.js",
        "/static/vendor/katex/fonts/KaTeX_Main-Regular.woff2",
        "/static/vendor/katex/fonts/KaTeX_Math-Italic.woff2",
    ]:
        response = client.get(asset)
        assert response.status_code == 200, asset
        assert len(response.content) > 0


def test_programs_filter(client: TestClient) -> None:
    response = client.get("/programs", params={"city": "Москва"})
    assert response.status_code == 200
    assert "МГУ" in response.text
    assert "ЛЭТИ" not in response.text


def test_login_and_profile(client: TestClient) -> None:
    _login(client, "applicant", "applicant123")
    profile = client.get("/profile")
    assert profile.status_code == 200
    saved = client.post(
        "/profile",
        data={
            "education": "Прикладная математика",
            "preferred_directions": "СППР",
            "preferred_city": "Санкт-Петербург",
            "budget_rub": "300000",
            "study_form": "очная",
            "priority_criteria": ["reputation", "career"],
        },
        follow_redirects=False,
    )
    assert saved.status_code == 303
    assert saved.headers["location"] == "/profile?saved=1"
    assert "Прикладная математика" in client.get("/profile").text


def test_anonymous_redirected_from_tasks(client: TestClient) -> None:
    response = client.get("/tasks", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/login"


def test_register_validation(client: TestClient) -> None:
    bad = client.post(
        "/register",
        data={"username": "ab", "password": "123", "display_name": "X"},
        follow_redirects=False,
    )
    assert bad.status_code == 303
    assert bad.headers["location"] == "/register?error=1"
    ok = client.post(
        "/register",
        data={"username": "newstudent", "password": "secret1", "display_name": "Новый"},
        follow_redirects=False,
    )
    assert ok.headers["location"] == "/profile"


def test_full_ahp_flow(client: TestClient) -> None:
    _login(client, "applicant", "applicant123")
    created = client.post(
        "/tasks",
        data={
            "title": "Выбор магистратуры",
            "criteria": ["reputation", "tuition", "location"],
            "programs": ["1", "2"],
        },
        follow_redirects=False,
    )
    assert created.status_code == 303
    task_url = created.headers["location"]
    task_id = task_url.rsplit("/", 1)[-1]

    page = client.get(task_url)
    assert page.status_code == 200
    assert "Попарное сравнение критериев" in page.text

    for i, j, value in [(0, 1, "3"), (0, 2, "2"), (1, 2, "1/2")]:
        response = client.post(
            f"/tasks/{task_id}/criteria-judgement",
            data={"i": i, "j": j, "value": value},
            follow_redirects=False,
        )
        assert response.status_code == 303
    for criterion in ("reputation", "tuition", "location"):
        response = client.post(
            f"/tasks/{task_id}/alternative-judgement",
            data={"criterion": criterion, "i": 0, "j": 1, "value": "2"},
            follow_redirects=False,
        )
        assert response.status_code == 303

    calculated = client.post(
        f"/tasks/{task_id}/calculate", data={"method": "normalize"}, follow_redirects=False
    )
    assert calculated.status_code == 303
    assert calculated.headers["location"] == f"/tasks/{task_id}/result"

    result = client.get(f"/tasks/{task_id}/result")
    assert result.status_code == 200
    assert "Итоговый рейтинг" in result.text
    assert "согласован" in result.text
    assert "Внимание" not in result.text

    api_result = client.get(f"/api/tasks/{task_id}/result")
    assert api_result.status_code == 200
    payload = api_result.json()
    assert payload["is_consistent"] is True
    assert len(payload["ranking"]) == 2
    assert payload["ranking"][0]["score"] > payload["ranking"][1]["score"]


def test_invalid_saaty_value_shows_error(client: TestClient) -> None:
    _login(client, "applicant", "applicant123")
    created = client.post(
        "/tasks",
        data={"title": "Задача", "criteria": ["reputation", "tuition"], "programs": ["1", "2"]},
        follow_redirects=False,
    )
    task_id = created.headers["location"].rsplit("/", 1)[-1]
    response = client.post(
        f"/tasks/{task_id}/criteria-judgement",
        data={"i": 0, "j": 1, "value": "10"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "error=" in response.headers["location"]


def test_admin_access_control(client: TestClient) -> None:
    _login(client, "applicant", "applicant123")
    forbidden = client.get("/admin", follow_redirects=False)
    assert forbidden.status_code == 307
    assert forbidden.headers["location"] == "/forbidden"
    assert client.get("/forbidden").status_code == 403
    client.post("/logout", follow_redirects=False)
    _login(client, "admin", "admin123")
    assert client.get("/admin").status_code == 200
    events = client.get("/api/admin/events")
    assert events.status_code == 200


def test_admin_crud_forms(client: TestClient) -> None:
    _login(client, "admin", "admin123")
    assert (
        client.post(
            "/admin/criteria",
            data={"code": "internships", "name": "Стажировки", "direction": "maximize"},
            follow_redirects=False,
        ).status_code
        == 303
    )
    assert (
        client.post(
            "/admin/universities",
            data={
                "name": "Новый вуз",
                "city": "Казань",
                "rating": "4.4",
                "website": "https://example.ru",
            },
            follow_redirects=False,
        ).status_code
        == 303
    )
    admin_page = client.get("/admin")
    assert "Новый вуз" in admin_page.text
    assert "internships" in admin_page.text


def test_compare_page(client: TestClient) -> None:
    _login(client, "applicant", "applicant123")
    page = client.get("/compare", params=[("ids", "1"), ("ids", "2")])
    assert page.status_code == 200
    assert "Сравнение программ" in page.text
    assert page.text.count("<th>") >= 3


def test_api_requires_auth(client: TestClient) -> None:
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/programs").status_code == 200
    assert client.get("/api/criteria").status_code == 200
    assert client.get("/api/health").json() == {"status": "ok"}


def test_no_unrendered_jinja_markers(client: TestClient) -> None:
    _login(client, "applicant", "applicant123")
    for url in ["/", "/programs", "/tasks", "/tasks/new", "/profile", "/compare", "/scenarios"]:
        response = client.get(url)
        assert response.status_code == 200
        assert "{{" not in response.text and "{%" not in response.text
        assert re.search(r"\{\{.*?\}\}", response.text) is None


def _create_and_calculate(client: TestClient, title: str = "Задача") -> str:
    created = client.post(
        "/tasks",
        data={
            "title": title,
            "criteria": ["reputation", "tuition"],
            "programs": ["1", "2"],
        },
        follow_redirects=False,
    )
    task_id = created.headers["location"].rsplit("/", 1)[-1]
    client.post(
        f"/tasks/{task_id}/alternative-judgement",
        data={"criterion": "tuition", "i": 0, "j": 1, "value": "3"},
        follow_redirects=False,
    )
    calculated = client.post(
        f"/tasks/{task_id}/calculate", data={"method": "normalize"}, follow_redirects=False
    )
    assert calculated.status_code == 303
    return task_id


def test_snapshots_history_flow(client: TestClient) -> None:
    _login(client, "applicant", "applicant123")
    task_id = _create_and_calculate(client, "История")
    # Второй расчёт другим методом.
    client.post(
        f"/tasks/{task_id}/calculate", data={"method": "eigenvector"}, follow_redirects=False
    )
    history = client.get(f"/tasks/{task_id}/history")
    assert history.status_code == 200
    assert "normalize" in history.text and "eigenvector" in history.text
    snapshots = []
    for line in history.text.splitlines():
        if "/history/" in line and "Открыть" in line:
            snapshots.append(line.split('href="')[1].split('"')[0])
    assert len(snapshots) >= 2
    snapshot_page = client.get(snapshots[0])
    assert snapshot_page.status_code == 200
    assert "Снимок расчёта" in snapshot_page.text
    assert "Итоговый рейтинг программ" in snapshot_page.text
    # Чужой пользователь не видит снимки.
    client.post("/logout", follow_redirects=False)
    _login(client, "admin", "admin123")
    assert client.get(snapshots[0]).status_code == 404


def test_scenarios_flow(client: TestClient) -> None:
    _login(client, "applicant", "applicant123")
    task_id = _create_and_calculate(client, "Сценарий")
    saved = client.post(
        f"/tasks/{task_id}/scenarios",
        data={"name": "Мой сценарий"},
        follow_redirects=False,
    )
    assert saved.status_code == 303
    assert saved.headers["location"] == "/scenarios?saved=1"
    page = client.get("/scenarios")
    assert page.status_code == 200
    assert "Мой сценарий" in page.text
    scenario_id = page.text.split("/scenarios/")[1].split("/delete")[0]
    deleted = client.post(f"/scenarios/{scenario_id}/delete", follow_redirects=False)
    assert deleted.status_code == 303
    assert "Мой сценарий" not in client.get("/scenarios").text


def test_result_sorting(client: TestClient) -> None:
    _login(client, "applicant", "applicant123")
    task_id = _create_and_calculate(client, "Сортировка")
    by_name = client.get(f"/tasks/{task_id}/result", params={"sort": "name", "order": "desc"})
    assert by_name.status_code == 200
    assert "По названию" in by_name.text
    by_criterion = client.get(
        f"/tasks/{task_id}/result", params={"sort": "tuition", "order": "asc"}
    )
    assert by_criterion.status_code == 200
    # При сортировке по вкладу критерия порядок строк меняется (номера мест сохраняются).
    rows = [line for line in by_criterion.text.splitlines() if 'class="bar-label"' in line]
    assert len(rows) == 2
    default = client.get(f"/tasks/{task_id}/result")
    default_rows = [line for line in default.text.splitlines() if 'class="bar-label"' in line]
    assert rows[0] != default_rows[0]


def test_consistency_indicators_on_task_page(client: TestClient) -> None:
    _login(client, "applicant", "applicant123")
    created = client.post(
        "/tasks",
        data={"title": "ОС", "criteria": ["reputation", "tuition"], "programs": ["1", "2"]},
        follow_redirects=False,
    )
    task_id = created.headers["location"].rsplit("/", 1)[-1]
    page = client.get(f"/tasks/{task_id}")
    assert "ОС =" in page.text
    assert "согласована" in page.text


def test_admin_edit_forms(client: TestClient) -> None:
    _login(client, "admin", "admin123")
    page = client.get("/admin")
    assert "/admin/universities/1/edit" in page.text
    assert "/admin/programs/1/edit" in page.text
    edit_university = client.get("/admin/universities/1/edit")
    assert edit_university.status_code == 200
    assert "Редактирование вуза" in edit_university.text
    saved = client.post(
        "/admin/universities/1",
        data={
            "name": "СПбГЭТУ «ЛЭТИ» (обновлён)",
            "city": "Санкт-Петербург",
            "rating": "4.7",
            "website": "https://etu.ru",
        },
        follow_redirects=False,
    )
    assert saved.status_code == 303
    assert "обновлён" in client.get("/admin").text
    edit_program = client.get("/admin/programs/1/edit")
    assert edit_program.status_code == 200
    saved_program = client.post(
        "/admin/programs/1",
        data={
            "university_id": "1",
            "title": "Прикладная математика и информатика",
            "direction": "01.04.02",
            "description": "Новое описание",
            "curriculum": "План",
            "requirements": "Требования",
            "study_form": "очная",
            "duration_years": "2",
            "tuition_rub": "310000",
            "city": "Санкт-Петербург",
            "dormitory": "1",
            "teachers": "Преподаватели",
            "career": "Карьера",
            "url": "https://etu.ru",
        },
        follow_redirects=False,
    )
    assert saved_program.status_code == 303
    detail = client.get("/programs/1")
    assert "310" in detail.text or "310000" in detail.text or "310\u00a0000" in detail.text


def test_admin_csv_export_import(client: TestClient) -> None:
    _login(client, "admin", "admin123")
    exported = client.get("/admin/export.csv")
    assert exported.status_code == 200
    assert "text/csv" in exported.headers["content-type"]
    csv_text = exported.text
    assert "university;city;title" in csv_text
    assert "ИТМО" in csv_text
    # Изменяем стоимость в CSV и импортируем обратно.
    modified = csv_text.replace("450000", "455000")
    imported = client.post("/admin/import", data={"csv_text": modified}, follow_redirects=False)
    assert imported.status_code == 303
    assert "imported=" in imported.headers["location"]
    programs = client.get("/api/programs").json()
    itmo = next(item for item in programs if item["university"] == "ИТМО")
    assert itmo["tuition_rub"] == 455000
    # Импорт новой строки создаёт программу и вуз.
    new_csv = (
        "university;city;title;tuition_rub;program_city\n"
        "Новый вуз;Томск;Новая программа;150000;Томск\n"
    )
    imported_new = client.post("/admin/import", data={"csv_text": new_csv}, follow_redirects=False)
    assert "imported=1" in imported_new.headers["location"]
    titles = [item["title"] for item in client.get("/api/programs").json()]
    assert "Новая программа" in titles
    # Некорректный CSV не ломает приложение.
    bad = client.post("/admin/import", data={"csv_text": "a;b\n1;2\n"}, follow_redirects=False)
    assert bad.status_code == 303
    assert "error=" in bad.headers["location"]


def test_admin_import_rejects_non_admin(client: TestClient) -> None:
    _login(client, "applicant", "applicant123")
    response = client.post(
        "/admin/import", data={"csv_text": "university;title\nX;Y\n"}, follow_redirects=False
    )
    assert response.status_code == 307
    assert response.headers["location"] == "/forbidden"
