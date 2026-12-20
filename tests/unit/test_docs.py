"""Проверки «документация как код»: конфигурация MkDocs и ссылки на модули."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
MKDOCS = ROOT / "mkdocs.yml"


def test_mkdocs_config_exists_and_points_to_docs() -> None:
    config = MKDOCS.read_text(encoding="utf-8")
    assert "docs_dir: docs" in config
    assert "site_name:" in config
    assert "mkdocstrings" in config


def test_nav_pages_exist() -> None:
    config = MKDOCS.read_text(encoding="utf-8")
    nav_pages = re.findall(r":\s*([A-Za-z0-9_./-]+\.md)\s*$", config, flags=re.MULTILINE)
    assert nav_pages, "в mkdocs.yml не найдено страниц навигации"
    missing = [page for page in nav_pages if not (DOCS / page).exists()]
    assert missing == [], f"страницы из nav отсутствуют в docs/: {missing}"


def test_reference_modules_importable() -> None:
    """Каждый модуль из docs/reference/index.md существует и импортируется."""
    import importlib

    text = (DOCS / "reference" / "index.md").read_text(encoding="utf-8")
    modules = re.findall(r"^:::\s+([a-zA-Z0-9_.]+)", text, flags=re.MULTILINE)
    assert len(modules) >= 15
    for module in modules:
        importlib.import_module(module)


def test_readme_links_to_docs_exist() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    links = re.findall(r"\]\((docs/[^)]+\.md)\)", readme)
    assert links, "README не ссылается на документацию"
    missing = [link for link in links if not (ROOT / link).exists()]
    assert missing == [], f"битые ссылки в README: {missing}"


def test_docs_index_links_exist() -> None:
    index = (DOCS / "index.md").read_text(encoding="utf-8")
    links = re.findall(r"\]\(([^)#]+\.md)\)", index)
    assert links
    missing = [link for link in links if not (DOCS / link).exists()]
    assert missing == [], f"битые ссылки в docs/index.md: {missing}"


def test_docs_have_no_placeholders() -> None:
    for path in DOCS.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        assert "TODO" not in text and "FIXME" not in text, f"заглушка в {path}"
