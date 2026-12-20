"""Интеграционный тест миграций Alembic: upgrade head -> downgrade base -> upgrade head."""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _run_alembic(database_url: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["DATABASE_URL"] = database_url
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def _tables(path: Path) -> set[str]:
    connection = sqlite3.connect(path)
    try:
        rows = connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        return {row[0] for row in rows}
    finally:
        connection.close()


def test_alembic_upgrade_and_downgrade(tmp_path: Path) -> None:
    db_path = tmp_path / "migrations.sqlite3"
    url = f"sqlite:///{db_path.as_posix()}"

    upgrade = _run_alembic(url, "upgrade", "head")
    assert upgrade.returncode == 0, upgrade.stderr
    tables = _tables(db_path)
    expected = {
        "users",
        "applicant_profiles",
        "criteria",
        "universities",
        "master_programs",
        "program_reviews",
        "comparison_tasks",
        "ranking_snapshots",
        "scenarios",
        "event_log",
        "alembic_version",
    }
    assert expected <= tables

    check = _run_alembic(url, "check")
    assert check.returncode == 0, check.stderr

    downgrade = _run_alembic(url, "downgrade", "base")
    assert downgrade.returncode == 0, downgrade.stderr
    remaining = _tables(db_path)
    assert "users" not in remaining
    assert "comparison_tasks" not in remaining

    again = _run_alembic(url, "upgrade", "head")
    assert again.returncode == 0, again.stderr
    assert expected <= _tables(db_path)
