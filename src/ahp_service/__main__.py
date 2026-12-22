"""Точка входа для запуска веб-сервиса: ``python -m ahp_service``.

Поддерживает выбор свободного порта (``--auto-port``), автоматическое открытие
браузера (``--open``) и запись реального URL в ``--url-file`` — это позволяет
запускать сервис в один клик, даже если порт 8000 уже занят.
"""

from __future__ import annotations

import argparse
import os
import socket
import threading
import time
import webbrowser
from contextlib import suppress
from pathlib import Path


def _port_is_free(host: str, port: int) -> bool:
    """Проверить, что порт можно занять: сначала попытка bind, затем connect."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        # SO_REUSEADDR на Windows позволяет bind поверх уже слушающего сокета,
        # поэтому дополнительно проверяем попыткой подключения.
        probe.settimeout(0.2)
        try:
            if probe.connect_ex((host, port)) == 0:
                return False
        except OSError:
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind((host, port))
        except OSError:
            return False
    return True


def find_free_port(host: str, preferred: int, attempts: int = 20) -> int:
    """Вернуть ``preferred``, если он свободен, иначе первый свободный порт рядом."""
    for port in range(preferred, preferred + attempts):
        if _port_is_free(host, port):
            return port
    for port in range(preferred - 1, preferred - attempts - 1, -1):
        if port > 0 and _port_is_free(host, port):
            return port
    raise RuntimeError(f"Не удалось найти свободный порт рядом с {preferred}")


def _open_browser_later(url: str, delay: float = 1.5) -> None:
    def _open() -> None:
        time.sleep(delay)
        with suppress(Exception):
            webbrowser.open(url)

    threading.Thread(target=_open, daemon=True).start()


def main(argv: list[str] | None = None) -> None:  # pragma: no cover - запуск сервера
    parser = argparse.ArgumentParser(description="Сервис поддержки принятия решений (AHP)")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    parser.add_argument(
        "--auto-port",
        action="store_true",
        help="Если порт занят, автоматически выбрать свободный",
    )
    parser.add_argument("--open", action="store_true", help="Открыть браузер после запуска")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Подготовить готовую демо-задачу: матрицы, рейтинг, история, сценарий и портфель",
    )
    parser.add_argument(
        "--url-file",
        default=os.environ.get("AHP_URL_FILE", ""),
        help="Файл, в который записать фактический URL сервера",
    )
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL", "sqlite:///./app_data/ahp.db"),
    )
    args = parser.parse_args(argv)

    import uvicorn

    from ahp_service.presentation.app import create_app

    host = args.host
    port = args.port
    if args.auto_port and not _port_is_free(host, port):
        port = find_free_port(host, port)
    url = f"http://{host}:{port}"
    if args.url_file:
        path = Path(args.url_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(url, encoding="utf-8")

    app = create_app(database_url=args.database_url)
    if args.demo:
        from ahp_service.demo import seed_demo

        state = app.state
        seed_demo(state.identity, state.catalog, state.tasks, state.portfolio)
        print(
            f"Демо-задачи готовы: {url}/tasks  "
            "(3 критерия и 8 критериев; вход: applicant / applicant123, раздел «Мои задачи»)"
        )
    if args.open:
        _open_browser_later(url)
    print(f"Сервис запущен: {url}  (документация API: {url}/docs)")
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":  # pragma: no cover
    main()
