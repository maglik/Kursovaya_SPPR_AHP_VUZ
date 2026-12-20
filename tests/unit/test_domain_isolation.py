"""Структурные тесты: домен не зависит от инфраструктуры и фреймворков."""

from __future__ import annotations

import ast
from pathlib import Path

DOMAIN_DIR = Path(__file__).resolve().parents[2] / "src" / "ahp_service" / "domain"
FORBIDDEN = {
    "fastapi",
    "starlette",
    "sqlalchemy",
    "alembic",
    "pydantic",
    "jinja2",
    "numpy",
    "pytest",
}


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    return names


def test_domain_has_no_infrastructure_imports() -> None:
    violations: list[str] = []
    for path in DOMAIN_DIR.rglob("*.py"):
        for name in _imports(path):
            if name in FORBIDDEN:
                violations.append(f"{path.name}: {name}")
    assert violations == [], violations
