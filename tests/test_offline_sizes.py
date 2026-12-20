"""The sizes the settings show before a book is saved (scripts/build_offline_sizes.py)."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.main import app
from scripts import build_offline_sizes


def test_the_committed_sizes_are_current():
    """They are shown as what saving takes, so they follow the data."""
    assert build_offline_sizes.TARGET.read_text(encoding="utf-8") == build_offline_sizes.render()


def test_every_book_the_settings_list_has_a_size():
    sizes = json.loads(build_offline_sizes.TARGET.read_text(encoding="utf-8"))["books"]
    listed = TestClient(app).get("/api/library").json()["books"]
    assert {book["id"] for book in listed} <= set(sizes)
    for own, everything in sizes.values():
        assert 0 < own <= everything


def test_the_bundle_is_the_main_books():
    sizes = json.loads(build_offline_sizes.TARGET.read_text(encoding="utf-8"))
    assert sizes["main"]
    assert set(sizes["main"]) <= set(sizes["books"])
    assert sizes["bundle"] == sum(sizes["books"][book_id][0] for book_id in sizes["main"])
