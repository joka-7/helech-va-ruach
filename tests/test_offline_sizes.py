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
    for entry in sizes.values():
        assert entry["text"] > 0
        assert set(entry) <= {"text", "english", "commentaries"}
