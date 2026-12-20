"""E2E-тесты оптимизации портфеля программ (Pyomo/MILO) через веб-интерфейс и API."""

from __future__ import annotations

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


def _calculated_task(client: TestClient) -> str:
    created = client.post(
        "/tasks",
        data={
            "title": "Портфель",
            "criteria": ["reputation", "tuition"],
            "programs": ["1", "2", "3", "4"],
        },
        follow_redirects=False,
    )
    task_id = created.headers["location"].rsplit("/", 1)[-1]
    client.post(
        f"/tasks/{task_id}/alternative-judgement",
        data={"criterion": "tuition", "i": 0, "j": 1, "value": "3"},
        follow_redirects=False,
    )
    client.post(f"/tasks/{task_id}/calculate", data={"method": "normalize"}, follow_redirects=False)
    return task_id


def test_portfolio_page_requires_result(client: TestClient) -> None:
    _login(client, "applicant", "applicant123")
    created = client.post(
        "/tasks",
        data={"title": "Без расчёта", "criteria": ["reputation"], "programs": ["1", "2"]},
        follow_redirects=False,
    )
    task_id = created.headers["location"].rsplit("/", 1)[-1]
    page = client.get(f"/tasks/{task_id}/portfolio")
    assert page.status_code == 200
    assert "Сначала рассчитайте рейтинг AHP" in page.text


def test_portfolio_page_shows_solution(client: TestClient) -> None:
    _login(client, "applicant", "applicant123")
    task_id = _calculated_task(client)
    page = client.get(
        f"/tasks/{task_id}/portfolio",
        params={"budget_rub": 600000, "min_programs": 1, "max_programs": 2},
    )
    assert page.status_code == 200
    assert "Оптимальный портфель" in page.text
    assert "pyomo" in page.text.lower()
    assert "Постановка задачи (MILO)" in page.text


def test_portfolio_infeasible_message(client: TestClient) -> None:
    _login(client, "applicant", "applicant123")
    task_id = _calculated_task(client)
    page = client.get(
        f"/tasks/{task_id}/portfolio",
        params={"budget_rub": 1000, "min_programs": 2, "max_programs": 3},
    )
    assert page.status_code == 200
    assert "допустимого портфеля не существует" in page.text


def test_portfolio_api_solution(client: TestClient) -> None:
    _login(client, "applicant", "applicant123")
    task_id = _calculated_task(client)
    response = client.get(
        f"/api/tasks/{task_id}/portfolio",
        params={"budget_rub": 600000, "max_programs": 2},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["solver"] in ("pyomo", "brute_force")
    assert payload["status"] == "optimal"
    assert len(payload["selected"]) >= 1
    assert payload["total_score"] > 0
    # Стоимость выбранных не превышает бюджет.
    assert payload["total_cost_rub"] <= 600000


def test_portfolio_api_requires_calculation_and_auth(client: TestClient) -> None:
    assert client.get("/api/tasks/x/portfolio").status_code == 401
    _login(client, "applicant", "applicant123")
    created = client.post(
        "/tasks",
        data={"title": "Без расчёта", "criteria": ["reputation"], "programs": ["1", "2"]},
        follow_redirects=False,
    )
    task_id = created.headers["location"].rsplit("/", 1)[-1]
    response = client.get(f"/api/tasks/{task_id}/portfolio")
    assert response.status_code == 409
    assert client.get("/api/tasks/missing/portfolio").status_code == 404


def test_portfolio_event_logged(client: TestClient) -> None:
    _login(client, "applicant", "applicant123")
    task_id = _calculated_task(client)
    client.get(f"/api/tasks/{task_id}/portfolio", params={"budget_rub": 600000})
    client.post("/logout", follow_redirects=False)
    _login(client, "admin", "admin123")
    events = client.get("/api/admin/events", params={"limit": 50}).json()
    assert any(event["event_type"] == "PortfolioSolved" for event in events)
