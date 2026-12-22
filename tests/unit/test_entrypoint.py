"""Тесты запуска в один клик: выбор свободного порта и CLI-аргументы."""

from __future__ import annotations

import socket

from ahp_service.__main__ import _port_is_free, find_free_port


def test_find_free_port_returns_requested_when_free() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        free_port = probe.getsockname()[1]
    assert _port_is_free("127.0.0.1", free_port)


def test_find_free_port_skips_busy_port() -> None:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    busy_port = listener.getsockname()[1]
    try:
        assert not _port_is_free("127.0.0.1", busy_port)
        found = find_free_port("127.0.0.1", busy_port)
        assert found != busy_port
        assert _port_is_free("127.0.0.1", found)
    finally:
        listener.close()


def test_url_file_written(tmp_path, monkeypatch) -> None:
    """``main`` пишет URL в --url-file до запуска сервера (uvicorn подменён)."""
    import ahp_service.__main__ as entry

    captured: dict[str, object] = {}

    def fake_run(app, host, port, log_level="info"):  # noqa: ANN001, ANN202
        captured["host"] = host
        captured["port"] = port
        captured["log_level"] = log_level

    monkeypatch.setattr("uvicorn.run", fake_run)
    monkeypatch.setattr("ahp_service.presentation.app.create_app", lambda database_url: object())
    monkeypatch.setattr(
        entry, "_open_browser_later", lambda url, delay=1.5: captured.setdefault("url", url)
    )

    url_file = tmp_path / "url.txt"
    entry.main(
        [
            "--host",
            "127.0.0.1",
            "--port",
            "8123",
            "--url-file",
            str(url_file),
            "--database-url",
            "sqlite://",
        ]
    )
    assert url_file.read_text(encoding="utf-8") == "http://127.0.0.1:8123"
    assert captured["port"] == 8123
    assert captured["host"] == "127.0.0.1"


def test_demo_flag_seeds_ready_task(tmp_path, monkeypatch) -> None:
    """``--demo`` вызывает seed_demo до запуска сервера и передаёт ему сервисы."""
    import types

    import ahp_service.__main__ as entry

    state = types.SimpleNamespace(
        identity=object(), catalog=object(), tasks=object(), portfolio=object()
    )
    fake_app = types.SimpleNamespace(state=state)
    captured: dict[str, object] = {}

    def fake_run(app, host, port, log_level="info"):  # noqa: ANN001, ANN202
        captured["app"] = app

    def fake_seed(identity, catalog, tasks, portfolio):  # noqa: ANN001, ANN202
        captured["seeded"] = (identity, catalog, tasks, portfolio)
        return "task123"

    monkeypatch.setattr("uvicorn.run", fake_run)
    monkeypatch.setattr("ahp_service.presentation.app.create_app", lambda database_url: fake_app)
    monkeypatch.setattr(entry, "_open_browser_later", lambda url, delay=1.5: None)
    monkeypatch.setattr("ahp_service.demo.seed_demo", fake_seed)

    entry.main(
        [
            "--host",
            "127.0.0.1",
            "--port",
            "8124",
            "--demo",
            "--url-file",
            str(tmp_path / "url.txt"),
            "--database-url",
            "sqlite://",
        ]
    )
    assert captured["app"] is fake_app
    assert captured["seeded"] == (state.identity, state.catalog, state.tasks, state.portfolio)


def test_auto_port_flag_picks_free_port(tmp_path, monkeypatch) -> None:
    import ahp_service.__main__ as entry

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    busy_port = listener.getsockname()[1]
    captured: dict[str, object] = {}

    def fake_run(app, host, port, log_level="info"):  # noqa: ANN001, ANN202
        captured["port"] = port

    monkeypatch.setattr("uvicorn.run", fake_run)
    monkeypatch.setattr("ahp_service.presentation.app.create_app", lambda database_url: object())
    monkeypatch.setattr(entry, "_open_browser_later", lambda url, delay=1.5: None)
    url_file = tmp_path / "url.txt"
    try:
        entry.main(
            [
                "--host",
                "127.0.0.1",
                "--port",
                str(busy_port),
                "--auto-port",
                "--url-file",
                str(url_file),
                "--database-url",
                "sqlite://",
            ]
        )
    finally:
        listener.close()
    assert captured["port"] != busy_port
    written = url_file.read_text(encoding="utf-8")
    assert written.startswith("http://127.0.0.1:")
    assert str(captured["port"]) in written
