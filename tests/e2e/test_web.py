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
    for url in ["/", "/programs", "/tasks", "/tasks/new", "/profile", "/compare"]:
        response = client.get(url)
        assert response.status_code == 200
        assert "{{" not in response.text and "{%" not in response.text
        assert re.search(r"\{\{.*?\}\}", response.text) is None
