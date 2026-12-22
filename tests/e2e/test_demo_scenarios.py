"""Приёмочные тесты демонстрационных сценариев (docs/06-demo-test-cases.md).

Проверяют точные числа из тест-кейсов TC-02…TC-18 и быструю подготовку
демо-задачи функцией ``seed_demo`` (флаг ``--demo`` / ``start.bat``).
"""

from __future__ import annotations

import re
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from ahp_service.demo import seed_demo
from ahp_service.presentation.app import create_app

CRITERIA = ["reputation", "tuition", "location"]
PROGRAMS = ["1", "2", "3", "4"]
TITLES = {
    "1": "Прикладная математика и информатика",
    "2": "Искусственный интеллект и данные",
    "3": "Системный анализ и управление",
    "4": "Исследование операций и теория принятия решений",
}
CRITERIA_JUDGEMENTS = ((0, 1, "3"), (0, 2, "2"), (1, 2, "1/2"))
ALT_JUDGEMENTS: dict[str, tuple[tuple[int, int, str], ...]] = {
    "reputation": ((0, 1, "2"), (0, 2, "3"), (0, 3, "4"), (1, 2, "2"), (1, 3, "3"), (2, 3, "2")),
    "tuition": ((0, 1, "2"), (0, 2, "1/2"), (0, 3, "2"), (1, 2, "1/3"), (1, 3, "1"), (2, 3, "3")),
    "location": ((0, 1, "1"), (0, 2, "2"), (0, 3, "3"), (1, 2, "2"), (1, 3, "3"), (2, 3, "2")),
}
EXPECTED_SCORES = {
    "normalize": {"1": "0.3984", "2": "0.2767", "3": "0.2175", "4": "0.1073"},
    "eigenvector": {"1": "0.3993", "2": "0.2768", "3": "0.2170", "4": "0.1069"},
    "geometric": {"1": "0.3991", "2": "0.2771", "3": "0.2169", "4": "0.1068"},
}
EXPECTED_WEIGHTS = {
    "normalize": ["0.5390", "0.1638", "0.2973"],
    "eigenvector": ["0.5396", "0.1634", "0.2970"],
    "geometric": ["0.5396", "0.1634", "0.2970"],
}
EXPECTED_CONTRIBUTIONS = {
    "1": {"reputation": "0.2511", "tuition": "0.0431", "location": "0.1043"},
    "2": {"reputation": "0.1494", "tuition": "0.0231", "location": "0.1043"},
    "3": {"reputation": "0.0868", "tuition": "0.0745", "location": "0.0563"},
    "4": {"reputation": "0.0517", "tuition": "0.0231", "location": "0.0325"},
}
FULL_TITLE = "Выбор магистратуры 2027 (8 критериев)"
FULL_SCENARIO = "Полный выбор — 8 критериев"
FULL_CRITERIA = [
    "reputation",
    "tuition",
    "location",
    "curriculum",
    "reviews",
    "career",
    "scholarships",
    "international",
]
FULL_WEIGHTS = [
    "0.2509",
    "0.1243",
    "0.0682",
    "0.1662",
    "0.0747",
    "0.1662",
    "0.0747",
    "0.0747",
]
FULL_SCORES = {"1": "0.2558", "2": "0.2990", "3": "0.1997", "4": "0.2454"}
FULL_CONTRIBUTIONS = {
    "1": {
        "reputation": "0.0475",
        "tuition": "0.0327",
        "location": "0.0204",
        "curriculum": "0.0468",
        "reviews": "0.0262",
        "career": "0.0464",
        "scholarships": "0.0214",
        "international": "0.0144",
    },
    "2": {
        "reputation": "0.0880",
        "tuition": "0.0175",
        "location": "0.0204",
        "curriculum": "0.0399",
        "reviews": "0.0262",
        "career": "0.0651",
        "scholarships": "0.0107",
        "international": "0.0311",
    },
    "3": {
        "reputation": "0.0274",
        "tuition": "0.0565",
        "location": "0.0204",
        "curriculum": "0.0234",
        "reviews": "0.0141",
        "career": "0.0274",
        "scholarships": "0.0214",
        "international": "0.0090",
    },
    "4": {
        "reputation": "0.0880",
        "tuition": "0.0175",
        "location": "0.0068",
        "curriculum": "0.0561",
        "reviews": "0.0082",
        "career": "0.0274",
        "scholarships": "0.0214",
        "international": "0.0201",
    },
}
FULL_RANKING_ORDER = [
    ("1", TITLES["2"]),
    ("2", TITLES["1"]),
    ("3", TITLES["4"]),
    ("4", TITLES["3"]),
]


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    database_path = tmp_path / f"demo_{uuid4().hex}.sqlite3"
    app = create_app(database_url=f"sqlite:///{database_path.as_posix()}", secret_key="test-secret")
    with TestClient(app) as test_client:
        yield test_client
    app.state.uow_factory.close()


def _login(client: TestClient, username: str = "applicant", password: str = "applicant123") -> None:
    response = client.post(
        "/login", data={"username": username, "password": password}, follow_redirects=False
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/tasks"


def _logout(client: TestClient) -> None:
    response = client.post("/logout", follow_redirects=False)
    assert response.status_code == 303


def _create_demo_task(
    client: TestClient, *, title: str = "Выбор магистратуры 2027", judged: bool = True
) -> str:
    created = client.post(
        "/tasks",
        data={"title": title, "criteria": CRITERIA, "programs": PROGRAMS},
        follow_redirects=False,
    )
    assert created.status_code == 303
    task_id: str = created.headers["location"].rsplit("/", 1)[-1]
    if judged:
        for i, j, value in CRITERIA_JUDGEMENTS:
            response = client.post(
                f"/tasks/{task_id}/criteria-judgement",
                data={"i": i, "j": j, "value": value},
                follow_redirects=False,
            )
            assert response.status_code == 303
        for criterion, judgements in ALT_JUDGEMENTS.items():
            for i, j, value in judgements:
                response = client.post(
                    f"/tasks/{task_id}/alternative-judgement",
                    data={"criterion": criterion, "i": i, "j": j, "value": value},
                    follow_redirects=False,
                )
                assert response.status_code == 303
    return task_id


def _calculate(client: TestClient, task_id: str, method: str = "normalize") -> None:
    response = client.post(
        f"/tasks/{task_id}/calculate", data={"method": method}, follow_redirects=False
    )
    assert response.status_code == 303
    assert response.headers["location"] == f"/tasks/{task_id}/result"


def _bar_labels(html: str) -> list[tuple[str, str]]:
    return re.findall(r"<strong>(\d+)\. ([^<]+)</strong>", html)


def _assert_result(payload: dict, method: str) -> None:
    assert payload["method"] == method
    assert payload["is_consistent"] is True
    weights = payload["criteria_weights"]
    assert [f"{weights[code]:.4f}" for code in CRITERIA] == EXPECTED_WEIGHTS[method]
    consistency = payload["criteria_consistency"]
    assert consistency["is_consistent"] is True
    assert f"{consistency['lambda_max']:.4f}" == "3.0092"
    assert f"{consistency['consistency_index']:.4f}" == "0.0046"
    assert f"{consistency['consistency_ratio']:.4f}" == "0.0079"
    ranking = payload["ranking"]
    assert [row["rank"] for row in ranking] == [1, 2, 3, 4]
    assert [row["name"] for row in ranking] == [TITLES[key] for key in PROGRAMS]
    assert {row["id"]: f"{row['score']:.4f}" for row in ranking} == EXPECTED_SCORES[method]


def test_demo_tc02_roles_and_login(client: TestClient) -> None:
    anonymous = client.get("/admin", follow_redirects=False)
    assert anonymous.status_code == 307
    assert anonymous.headers["location"] == "/login"
    bad = client.post(
        "/login", data={"username": "applicant", "password": "wrong"}, follow_redirects=False
    )
    assert bad.status_code == 303
    assert bad.headers["location"] == "/login?error=1"
    assert "Неверное имя пользователя или пароль." in client.get("/login?error=1").text

    _login(client)
    forbidden = client.get("/admin", follow_redirects=False)
    assert forbidden.status_code == 307
    assert forbidden.headers["location"] == "/forbidden"
    page = client.get("/forbidden")
    assert page.status_code == 403
    assert "Доступ запрещён" in page.text

    _logout(client)
    _login(client, "admin", "admin123")
    admin = client.get("/admin")
    assert admin.status_code == 200
    assert "Администрирование" in admin.text
    assert "Экспорт и импорт справочника" in admin.text


def test_demo_tc04_catalog_filter_card_and_review(client: TestClient) -> None:
    _login(client)
    moscow = client.get("/programs", params={"city": "Москва"})
    assert moscow.status_code == 200
    assert "МГУ" in moscow.text
    assert "ЛЭТИ" not in moscow.text
    assert "Показано: 1" in moscow.text
    search = client.get("/programs", params={"q": "ИТМО"})
    assert TITLES["2"] in search.text
    assert TITLES["1"] not in search.text

    card = client.get("/programs/1")
    for block in (
        "Описание",
        "Учебный план",
        "Требования к поступлению",
        "Преподаватели",
        "Карьерные перспективы",
        "Отзывы (1)",
    ):
        assert block in card.text
    assert "★ 5.0" in card.text

    review = client.post(
        "/programs/1/reviews",
        data={"author": "Тестовый абитуриент", "rating": "4", "text": "Отличная программа"},
        follow_redirects=False,
    )
    assert review.status_code == 303
    assert review.headers["location"] == "/programs/1#reviews"
    card_after = client.get("/programs/1").text
    assert "Отзывы (2)" in card_after
    assert "★ 4.5" in card_after
    catalog = client.get("/programs").text
    assert "★ 4.5" in catalog
    assert "(2)</span>" in catalog


def test_demo_tc05_compare(client: TestClient) -> None:
    _login(client)
    page = client.get("/compare", params=[("ids", "1"), ("ids", "2")])
    assert page.status_code == 200
    assert "<th>Характеристика</th>" in page.text
    assert TITLES["1"] in page.text and TITLES["2"] in page.text
    for row in (
        "Вуз",
        "Город",
        "Направление",
        "Стоимость",
        "Форма / срок",
        "Общежитие",
        "Рейтинг",
        "Учебный план",
        "Карьера",
    ):
        assert f"<td>{row}</td>" in page.text


def test_demo_tc06_validation(client: TestClient) -> None:
    _login(client)
    one = client.post(
        "/tasks",
        data={"title": "Мало программ", "criteria": CRITERIA, "programs": ["1"]},
        follow_redirects=False,
    )
    assert one.status_code == 303
    assert one.headers["location"] == "/tasks/new?error=need_two"
    assert "Выберите минимум две программы магистратуры." in client.get(
        one.headers["location"]
    ).text
    no_criteria = client.post(
        "/tasks",
        data={"title": "Без критериев", "programs": ["1", "2"]},
        follow_redirects=False,
    )
    assert no_criteria.status_code == 303
    assert no_criteria.headers["location"] == "/tasks/new?error=need_criteria"
    assert "Выберите хотя бы один критерий." in client.get(no_criteria.headers["location"]).text


def test_demo_tc07_criteria_consistency_and_negative(client: TestClient) -> None:
    _login(client)
    task_id = _create_demo_task(client, judged=False)
    for i, j, value in CRITERIA_JUDGEMENTS:
        response = client.post(
            f"/tasks/{task_id}/criteria-judgement",
            data={"i": i, "j": j, "value": value},
            follow_redirects=False,
        )
        assert response.status_code == 303
    page = client.get(f"/tasks/{task_id}").text
    assert "ОС = 0.0079 — согласована" in page
    assert "3.0092" in page
    assert "0.0046" in page
    assert '<td class="reverse">1/3</td>' in page
    assert '<td class="reverse">1/2</td>' in page

    for i, j, value in ((0, 1, "9"), (1, 2, "9"), (0, 2, "1/9")):
        response = client.post(
            f"/tasks/{task_id}/criteria-judgement",
            data={"i": i, "j": j, "value": value},
            follow_redirects=False,
        )
        assert response.status_code == 303
    negative = client.get(f"/tasks/{task_id}").text
    assert "ОС = 6.1303 — нарушена (норма ≤ 0,1)" in negative
    assert "10.1111" in negative

    for i, j, value in CRITERIA_JUDGEMENTS:
        client.post(
            f"/tasks/{task_id}/criteria-judgement",
            data={"i": i, "j": j, "value": value},
            follow_redirects=False,
        )
    assert "ОС = 0.0079 — согласована" in client.get(f"/tasks/{task_id}").text


def test_demo_tc08_alternative_matrices(client: TestClient) -> None:
    _login(client)
    task_id = _create_demo_task(client)
    page = client.get(f"/tasks/{task_id}").text
    assert "ОС = 0.0079 — согласована" in page
    assert page.count("ОС = 0.0115 — согласована") == 1
    assert page.count("ОС = 0.0038 — согласована") == 2
    assert "6/6, 6/6, 6/6" in page
    assert 'class="unjudged"' not in page


def test_demo_tc09_ranking_and_three_methods(client: TestClient) -> None:
    _login(client)
    task_id = _create_demo_task(client)
    _calculate(client, task_id, "normalize")

    page = client.get(f"/tasks/{task_id}/result").text
    assert "Все матрицы согласованы (ОС ≤ 0,1). Рейтинг можно интерпретировать." in page
    for text in (
        "0.5390",
        "0.1638",
        "0.2973",
        "53.9 %",
        "16.4 %",
        "29.7 %",
        "3.0092",
        "0.0046",
        "0.0079",
    ):
        assert text in page
    assert _bar_labels(page) == [
        ("1", TITLES["1"]),
        ("2", TITLES["2"]),
        ("3", TITLES["3"]),
        ("4", TITLES["4"]),
    ]

    payload = client.get(f"/api/tasks/{task_id}/result").json()
    _assert_result(payload, "normalize")
    for row in payload["ranking"]:
        contributions = {code: f"{value:.4f}" for code, value in row["contributions"].items()}
        assert contributions == EXPECTED_CONTRIBUTIONS[row["id"]]

    for method in ("eigenvector", "geometric"):
        _calculate(client, task_id, method)
        _assert_result(client.get(f"/api/tasks/{task_id}/result").json(), method)


def test_demo_tc10_sorting(client: TestClient) -> None:
    _login(client)
    task_id = _create_demo_task(client)
    _calculate(client, task_id, "normalize")

    by_tuition = client.get(
        f"/tasks/{task_id}/result", params={"sort": "tuition", "order": "desc"}
    )
    assert by_tuition.status_code == 200
    assert _bar_labels(by_tuition.text) == [
        ("3", TITLES["3"]),
        ("1", TITLES["1"]),
        ("2", TITLES["2"]),
        ("4", TITLES["4"]),
    ]
    by_name = client.get(f"/tasks/{task_id}/result", params={"sort": "name", "order": "asc"})
    assert _bar_labels(by_name.text) == [
        ("2", TITLES["2"]),
        ("4", TITLES["4"]),
        ("1", TITLES["1"]),
        ("3", TITLES["3"]),
    ]
    by_score = client.get(f"/tasks/{task_id}/result", params={"sort": "score", "order": "desc"})
    default = client.get(f"/tasks/{task_id}/result")
    assert _bar_labels(by_score.text) == _bar_labels(default.text)


def test_demo_tc11_history_and_snapshots(client: TestClient) -> None:
    _login(client)
    task_id = _create_demo_task(client)
    for method in ("normalize", "eigenvector", "geometric"):
        _calculate(client, task_id, method)
    history = client.get(f"/tasks/{task_id}/history")
    assert history.status_code == 200
    for method in ("normalize", "eigenvector", "geometric"):
        assert f"<td>{method}</td>" in history.text
    assert history.text.count(TITLES["1"]) == 3
    links = re.findall(rf'href="(/tasks/{task_id}/history/\d+)"', history.text)
    assert len(links) == 3
    assert len(set(links)) == 3
    snapshot = client.get(links[0])
    assert snapshot.status_code == 200
    assert "Снимок расчёта" in snapshot.text
    assert "Все матрицы были согласованы (ОС ≤ 0,1)." in snapshot.text
    assert "0.3991" in snapshot.text


def test_demo_tc12_scenarios(client: TestClient) -> None:
    _login(client)
    task_id = _create_demo_task(client)
    _calculate(client, task_id)
    saved = client.post(
        f"/tasks/{task_id}/scenarios",
        data={"name": "Поступление 2027"},
        follow_redirects=False,
    )
    assert saved.status_code == 303
    assert saved.headers["location"] == "/scenarios?saved=1"
    page = client.get("/scenarios?saved=1")
    assert "Сценарий сохранён." in page.text
    assert "Поступление 2027" in page.text
    assert f'href="/tasks/{task_id}/result"' in page.text
    assert f'href="/tasks/{task_id}/history"' in page.text
    delete_url = re.search(r'action="(/scenarios/\d+/delete)"', page.text)
    assert delete_url is not None
    deleted = client.post(delete_url.group(1), follow_redirects=False)
    assert deleted.status_code == 303
    after = client.get("/scenarios").text
    assert "Поступление 2027" not in after
    assert "Сценариев пока нет" in after


def test_demo_tc13_portfolio_cases(client: TestClient) -> None:
    _login(client)
    task_id = _create_demo_task(client)
    _calculate(client, task_id, "normalize")
    page_url = f"/tasks/{task_id}/portfolio"
    api_url = f"/api/tasks/{task_id}/portfolio"

    first_page = client.get(
        page_url, params={"budget_rub": 700000, "min_programs": 1, "max_programs": 2}
    )
    assert first_page.status_code == 200
    assert "Найден оптимальный портфель" in first_page.text
    assert "0.6159" in first_page.text
    assert "550\u00a0000 ₽" in first_page.text
    assert TITLES["1"] in first_page.text
    assert TITLES["3"] in first_page.text
    assert "Метод решения:" in first_page.text

    payload = client.get(
        api_url, params={"budget_rub": 700000, "min_programs": 1, "max_programs": 2}
    ).json()
    assert payload["solver"] in ("pyomo", "brute_force")
    if payload["solver"] == "pyomo":
        assert "(Pyomo + HiGHS)" in first_page.text
        assert "Метод решения: pyomo." in first_page.text
    assert payload["status"] == "optimal"
    assert {item["id"] for item in payload["selected"]} == {"1", "3"}
    assert f"{payload['total_score']:.4f}" == "0.6159"
    assert payload["total_cost_rub"] == 550000

    cases = [
        (
            {"budget_rub": 800000, "min_programs": 1, "max_programs": 3},
            {"1", "2"},
            "0.6751",
            740000,
        ),
        (
            {"budget_rub": 700000, "min_programs": 1, "max_programs": 2, "mandatory": ["2"]},
            {"2"},
            "0.2767",
            450000,
        ),
    ]
    for params, selected_ids, score, cost in cases:
        solution = client.get(api_url, params=params).json()
        assert solution["status"] == "optimal"
        assert {item["id"] for item in solution["selected"]} == selected_ids
        assert f"{solution['total_score']:.4f}" == score
        assert solution["total_cost_rub"] == cost
        page = client.get(page_url, params=params)
        assert "Найден оптимальный портфель" in page.text

    infeasible = client.get(
        page_url, params={"budget_rub": 100000, "min_programs": 1, "max_programs": 3}
    )
    assert "При заданных ограничениях допустимого портфеля не существует" in infeasible.text
    api_infeasible = client.get(
        api_url, params={"budget_rub": 100000, "min_programs": 1, "max_programs": 3}
    ).json()
    assert api_infeasible["status"] == "infeasible"
    assert api_infeasible["selected"] == []
    assert api_infeasible["total_cost_rub"] == 0


def test_demo_tc14_admin_edits(client: TestClient) -> None:
    _login(client, "admin", "admin123")
    university = client.post(
        "/admin/universities/4",
        data={
            "name": "МГУ им. М.В. Ломоносова",
            "city": "Москва",
            "rating": "4.7",
            "website": "https://msu.ru",
        },
        follow_redirects=False,
    )
    assert university.status_code == 303
    assert university.headers["location"] == "/admin?saved=1#universities"
    assert "Изменения сохранены." in client.get("/admin?saved=1").text
    assert "★ 4.7" in client.get("/programs/4").text
    assert "★ 4.7" in client.get("/programs").text

    program = client.post(
        "/admin/programs/1",
        data={
            "university_id": "1",
            "title": TITLES["1"],
            "direction": "01.04.02",
            "description": "Магистерская программа по методам поддержки принятия решений.",
            "curriculum": "Методы оптимизации; теория принятия решений.",
            "requirements": "Бакалавриат по IT/математике.",
            "study_form": "очная",
            "duration_years": "2",
            "tuition_rub": "310000",
            "city": "Санкт-Петербург",
            "dormitory": "1",
            "teachers": "д.т.н., проф. Васильев Н.В.",
            "career": "Аналитик данных, аналитик СППР.",
            "url": "https://etu.ru",
        },
        follow_redirects=False,
    )
    assert program.status_code == 303
    assert program.headers["location"] == "/admin?saved=1#programs"
    assert "310\u00a0000 ₽" in client.get("/programs/1").text
    assert "310\u00a0000 ₽" in client.get("/programs").text

    created = client.post(
        "/admin/criteria",
        data={"code": "internships", "name": "Стажировки", "direction": "maximize"},
        follow_redirects=False,
    )
    assert created.status_code == 303
    assert created.headers["location"] == "/admin#criteria"
    assert "internships" in client.get("/api/criteria").text

    duplicate = client.post(
        "/admin/criteria",
        data={"code": "internships", "name": "Стажировки", "direction": "maximize"},
        follow_redirects=False,
    )
    assert duplicate.headers["location"] == "/admin?error=1#criteria"
    assert "Операция не выполнена: проверьте данные." in client.get("/admin?error=1").text

    criterion = next(
        item for item in client.app.state.catalog.list_criteria() if item.code == "internships"
    )
    removed = client.post(f"/admin/criteria/{criterion.id}/delete", follow_redirects=False)
    assert removed.status_code == 303
    assert removed.headers["location"] == "/admin#criteria"
    assert "internships" not in client.get("/api/criteria").text


def test_demo_tc15_csv_export_import(client: TestClient) -> None:
    _login(client, "admin", "admin123")
    exported = client.get("/admin/export.csv")
    assert exported.status_code == 200
    assert "text/csv" in exported.headers["content-type"]
    csv_text = exported.text.lstrip("\ufeff")
    expected_header = (
        "university;city;title;direction;description;curriculum;requirements;study_form;"
        "duration_years;tuition_rub;program_city;dormitory;teachers;career;url;archived"
    )
    assert csv_text.splitlines()[0] == expected_header
    assert csv_text.count("450000") == 1
    modified = csv_text.replace("450000", "455000")
    imported = client.post("/admin/import", data={"csv_text": modified}, follow_redirects=False)
    assert imported.status_code == 303
    assert imported.headers["location"] == "/admin?imported=0&updated=4&skipped=0#programs"
    message = client.get(imported.headers["location"])
    assert "Импорт завершён: создано 0, обновлено 4, пропущено 0." in message.text
    programs = client.get("/api/programs").json()
    itmo = next(item for item in programs if item["university"] == "ИТМО")
    assert itmo["tuition_rub"] == 455000
    assert "455\u00a0000 ₽" in client.get("/programs").text


def test_demo_tc17_event_log(client: TestClient) -> None:
    _login(client)
    task_id = _create_demo_task(client)
    _calculate(client, task_id, "normalize")
    client.get(
        f"/api/tasks/{task_id}/portfolio", params={"budget_rub": 700000, "max_programs": 2}
    )
    forbidden = client.get("/api/admin/events")
    assert forbidden.status_code == 403
    assert forbidden.json()["detail"] == "Нужны права администратора"

    _logout(client)
    _login(client, "admin", "admin123")
    events = client.get("/api/admin/events", params={"limit": 100}).json()
    assert events
    for event in events:
        assert {"event_id", "event_type", "aggregate_id", "occurred_at", "payload"} <= set(event)
    types = {event["event_type"] for event in events}
    assert {
        "ComparisonTaskCreated",
        "CriteriaMatrixChanged",
        "AlternativeMatrixChanged",
        "RankingCalculated",
        "RankingSnapshotSaved",
        "PortfolioSolved",
    } <= types


def test_demo_tc18_errors_and_access(client: TestClient) -> None:
    bad_registration = client.post(
        "/register",
        data={"username": "ab", "password": "123", "display_name": "X"},
        follow_redirects=False,
    )
    assert bad_registration.status_code == 303
    assert bad_registration.headers["location"] == "/register?error=1"
    assert (
        "Проверьте имя пользователя (от 3 символов) и пароль (от 6 символов)."
        in client.get("/register?error=1").text
    )

    _login(client)
    task_id = _create_demo_task(client, judged=False)
    _logout(client)
    _login(client, "admin", "admin123")
    foreign = client.get(f"/tasks/{task_id}")
    assert foreign.status_code == 404
    assert "404 — страница не найдена" in foreign.text
    _logout(client)
    anonymous_result = client.get(f"/api/tasks/{task_id}/result")
    assert anonymous_result.status_code == 401
    assert anonymous_result.json()["detail"] == "Требуется вход"

    _login(client)
    empty_task = _create_demo_task(client, title="Единичные матрицы", judged=False)
    _calculate(client, empty_task, "normalize")
    result = client.get(f"/tasks/{empty_task}/result").text
    assert "ОС = 0.0000" in result
    assert "согласована" in result
    assert _bar_labels(result) == [("1", TITLES[key]) for key in PROGRAMS]
    assert result.count("0.2500") >= 4

    invalid = client.post(
        f"/tasks/{task_id}/criteria-judgement",
        data={"i": 0, "j": 1, "value": "10"},
        follow_redirects=False,
    )
    assert invalid.status_code == 303
    assert invalid.headers["location"].startswith(f"/tasks/{task_id}?error=")
    assert "не входит в шкалу Саати 1–9" in client.get(invalid.headers["location"]).text


def test_demo_tc20_form_accepts_all_eight_criteria(client: TestClient) -> None:
    _login(client)
    created = client.post(
        "/tasks",
        data={"title": "Все 8 критериев", "criteria": FULL_CRITERIA, "programs": PROGRAMS},
        follow_redirects=False,
    )
    assert created.status_code == 303
    task_id = created.headers["location"].rsplit("/", 1)[-1]
    page = client.get(f"/tasks/{task_id}").text
    assert page.count("Шаг 2. Сравнение программ по критерию") == 8
    assert page.count("0/6") == 8
    assert "ОС = 0.0000 — согласована" in page
    response = client.post(
        f"/tasks/{task_id}/criteria-judgement",
        data={"i": 0, "j": 1, "value": "2"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "ОС = 0.0047 — согласована" in client.get(f"/tasks/{task_id}").text


def test_demo_tc20_full_eight_criteria_scenario(client: TestClient) -> None:
    """TC-20: полный выбор по 8 критериям — матрицы, рейтинг, история, портфели."""
    state = client.app.state
    seed_demo(state.identity, state.catalog, state.tasks, state.portfolio)
    _login(client)
    tasks_payload = client.get("/api/tasks").json()
    full = next(item for item in tasks_payload if item["title"] == FULL_TITLE)
    task_id = full["id"]
    assert full["criteria_count"] == 8
    assert full["alternatives_count"] == 4
    assert full["has_result"] is True
    assert full["winner"] == TITLES["2"]

    task_page = client.get(f"/tasks/{task_id}").text
    assert "ОС = 0.0109 — согласована" in task_page
    assert task_page.count("ОС = 0.0038 — согласована") == 3
    assert task_page.count("ОС = 0.0225 — согласована") == 2
    assert task_page.count("ОС = 0.0263 — согласована") == 1
    assert task_page.count("ОС = 0.0000 — согласована") == 2
    assert task_page.count("Шаг 2. Сравнение программ по критерию") == 8
    assert task_page.count("6/6") == 8

    result_page = client.get(f"/tasks/{task_id}/result").text
    assert "Все матрицы согласованы (ОС ≤ 0,1). Рейтинг можно интерпретировать." in result_page
    assert _bar_labels(result_page) == FULL_RANKING_ORDER
    for text in ("8.1071", "0.0153", "0.0109"):
        assert text in result_page

    payload = client.get(f"/api/tasks/{task_id}/result").json()
    assert payload["method"] == "normalize"
    assert payload["is_consistent"] is True
    weights = payload["criteria_weights"]
    assert [f"{weights[code]:.4f}" for code in FULL_CRITERIA] == FULL_WEIGHTS
    consistency = payload["criteria_consistency"]
    assert consistency["is_consistent"] is True
    assert f"{consistency['lambda_max']:.4f}" == "8.1071"
    assert f"{consistency['consistency_index']:.4f}" == "0.0153"
    assert f"{consistency['consistency_ratio']:.4f}" == "0.0109"
    ranking = payload["ranking"]
    assert [row["rank"] for row in ranking] == [1, 2, 3, 4]
    assert [row["name"] for row in ranking] == [
        TITLES["2"],
        TITLES["1"],
        TITLES["4"],
        TITLES["3"],
    ]
    assert {row["id"]: f"{row['score']:.4f}" for row in ranking} == FULL_SCORES
    for row in ranking:
        contributions = {code: f"{value:.4f}" for code, value in row["contributions"].items()}
        assert contributions == FULL_CONTRIBUTIONS[row["id"]]

    history = client.get(f"/tasks/{task_id}/history").text
    for method in ("normalize", "eigenvector", "geometric"):
        assert f"<td>{method}</td>" in history
    assert len(re.findall(rf'href="/tasks/{task_id}/history/\d+"', history)) == 3

    scenarios = client.get("/scenarios").text
    assert FULL_SCENARIO in scenarios

    portfolio_url = f"/api/tasks/{task_id}/portfolio"
    cases = [
        (
            {"budget_rub": 700000, "min_programs": 1, "max_programs": 2},
            {"1", "4"},
            "0.5013",
            680000,
        ),
        (
            {"budget_rub": 800000, "min_programs": 1, "max_programs": 3},
            {"1", "2"},
            "0.5549",
            740000,
        ),
        (
            {"budget_rub": 700000, "min_programs": 1, "max_programs": 2, "mandatory": ["2"]},
            {"2"},
            "0.2990",
            450000,
        ),
        (
            {"budget_rub": 600000, "min_programs": 1, "max_programs": 3},
            {"1", "3"},
            "0.4555",
            550000,
        ),
    ]
    for params, selected_ids, score, cost in cases:
        solution = client.get(portfolio_url, params=params).json()
        assert solution["status"] == "optimal"
        assert {item["id"] for item in solution["selected"]} == selected_ids
        assert f"{solution['total_score']:.4f}" == score
        assert solution["total_cost_rub"] == cost
    portfolio_page = client.get(
        f"/tasks/{task_id}/portfolio",
        params={"budget_rub": 700000, "min_programs": 1, "max_programs": 2},
    ).text
    assert "0.5013" in portfolio_page
    assert "680\u00a0000 ₽" in portfolio_page
    infeasible = client.get(
        portfolio_url, params={"budget_rub": 100000, "min_programs": 1, "max_programs": 3}
    ).json()
    assert infeasible["status"] == "infeasible"

    _calculate(client, task_id, "eigenvector")
    eigenvector = client.get(f"/api/tasks/{task_id}/result").json()
    assert {row["id"]: f"{row['score']:.4f}" for row in eigenvector["ranking"]} == {
        "1": "0.2552",
        "2": "0.2998",
        "3": "0.1989",
        "4": "0.2460",
    }
    _calculate(client, task_id, "geometric")
    geometric = client.get(f"/api/tasks/{task_id}/result").json()
    assert {row["id"]: f"{row['score']:.4f}" for row in geometric["ranking"]} == {
        "1": "0.2554",
        "2": "0.2997",
        "3": "0.1992",
        "4": "0.2457",
    }


def test_demo_seed_prepares_ready_task(client: TestClient) -> None:
    """Флаг --demo (start.bat) сразу создаёт готовые задачи для показа."""
    state = client.app.state
    task_id = seed_demo(state.identity, state.catalog, state.tasks, state.portfolio)
    assert seed_demo(state.identity, state.catalog, state.tasks, state.portfolio) == task_id

    _login(client)
    tasks_payload = client.get("/api/tasks").json()
    assert len(tasks_payload) == 2
    by_title = {item["title"]: item for item in tasks_payload}
    base = by_title["Выбор магистратуры 2027"]
    assert base["id"] == task_id
    assert base["has_result"] is True
    assert base["winner"] == TITLES["1"]
    full = by_title[FULL_TITLE]
    assert full["has_result"] is True
    assert full["winner"] == TITLES["2"]
    assert full["criteria_count"] == 8

    task_page = client.get(f"/tasks/{task_id}").text
    assert "ОС = 0.0079 — согласована" in task_page
    assert "ОС = 0.0115 — согласована" in task_page
    assert task_page.count("ОС = 0.0038 — согласована") == 2

    result = client.get(f"/tasks/{task_id}/result").text
    assert "Все матрицы согласованы (ОС ≤ 0,1). Рейтинг можно интерпретировать." in result
    assert _bar_labels(result) == [
        ("1", TITLES["1"]),
        ("2", TITLES["2"]),
        ("3", TITLES["3"]),
        ("4", TITLES["4"]),
    ]
    _assert_result(client.get(f"/api/tasks/{task_id}/result").json(), "normalize")

    history = client.get(f"/tasks/{task_id}/history").text
    for method in ("normalize", "eigenvector", "geometric"):
        assert f"<td>{method}</td>" in history
    assert len(re.findall(rf'href="/tasks/{task_id}/history/\d+"', history)) == 3

    scenarios = client.get("/scenarios").text
    assert "Поступление 2027" in scenarios
    assert "Выбор магистратуры 2027" in scenarios
    assert FULL_SCENARIO in scenarios

    params = {"budget_rub": 700000, "min_programs": 1, "max_programs": 2}
    portfolio = client.get(f"/api/tasks/{task_id}/portfolio", params=params).json()
    assert portfolio["status"] == "optimal"
    assert {item["id"] for item in portfolio["selected"]} == {"1", "3"}
    assert f"{portfolio['total_score']:.4f}" == "0.6159"
    assert portfolio["total_cost_rub"] == 550000
    portfolio_page = client.get(f"/tasks/{task_id}/portfolio", params=params).text
    assert "0.6159" in portfolio_page
    assert "550\u00a0000 ₽" in portfolio_page

    _logout(client)
    _login(client, "admin", "admin123")
    events = client.get("/api/admin/events", params={"limit": 100}).json()
    types = {event["event_type"] for event in events}
    assert {
        "ComparisonTaskCreated",
        "CriteriaMatrixChanged",
        "AlternativeMatrixChanged",
        "RankingCalculated",
        "RankingSnapshotSaved",
        "PortfolioSolved",
    } <= types
