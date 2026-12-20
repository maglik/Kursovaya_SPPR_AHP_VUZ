"""Точка входа для запуска веб-сервиса: ``python -m ahp_service``."""

from __future__ import annotations

import os


def main() -> None:  # pragma: no cover - запуск сервера
    import uvicorn

    from ahp_service.presentation.app import create_app

    database_url = os.environ.get("DATABASE_URL", "sqlite:///./app_data/ahp.db")
    app = create_app(database_url=database_url)
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":  # pragma: no cover
    main()
