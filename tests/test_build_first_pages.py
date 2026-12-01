"""Tests for scripts/build_first_pages.py: the first page of each book, shipped with the page."""

import importlib.util
import json
import sys
from pathlib import Path
from urllib.parse import urlencode

from fastapi.testclient import TestClient

from app.main import app, read_store

ROOT = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location(
    "build_first_pages", ROOT / "scripts" / "build_first_pages.py"
)
build_first_pages = importlib.util.module_from_spec(_SPEC)
sys.modules["build_first_pages"] = build_first_pages
_SPEC.loader.exec_module(build_first_pages)

client = TestClient(app)


class TestShippedFirstPages:
    def test_the_files_are_what_the_archives_give_now(self):
        expected = build_first_pages.shipped_pages(read_store)
        on_disk = {
            p.stem: p.read_text(encoding="utf-8") for p in build_first_pages.OUT.glob("*.json")
        }
        assert on_disk == expected, "rebuild with: python scripts/build_first_pages.py"

    def test_a_file_is_what_the_api_answers_for_the_books_first_page(self):
        book = read_store.books()[0]
        unit = book.units[0]
        query = urlencode({"book": book.id, "unit": unit.he, "page": unit.pages[0]})
        shipped = json.loads((build_first_pages.OUT / f"{book.id}.json").read_text("utf-8"))
        assert shipped == client.get(f"/api/read?{query}").json()

    def test_no_file_is_larger_than_the_limit(self):
        sizes = [p.stat().st_size for p in build_first_pages.OUT.glob("*.json")]
        assert sizes
        assert max(sizes) <= build_first_pages.MAX_BYTES
