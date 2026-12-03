"""Tests for scripts/build_daily_window.py: the daily cycles' next weeks, shipped with the page."""

import importlib.util
import json
import sys
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

ROOT = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location(
    "build_daily_window", ROOT / "scripts" / "build_daily_window.py"
)
build = importlib.util.module_from_spec(_SPEC)
sys.modules["build_daily_window"] = build
_SPEC.loader.exec_module(build)


def shipped(cycle: str) -> dict:
    return json.loads((build.OUT / f"{cycle}.json").read_text(encoding="utf-8"))


def cycles() -> list[str]:
    return [c["id"] for c in TestClient(app).get("/api/daily/cycles").json()["cycles"]]


class TestPageKey:
    def test_joins_book_unit_and_page_as_the_reader_saves_them(self):
        portion = {"book": "mishneh-torah", "unit": "הלכות שחיטה", "page": 6}

        assert build.page_key(portion) == "mishneh-torah|הלכות שחיטה|6"


class TestWindowDates:
    @pytest.mark.parametrize(("days", "last"), [(1, date(2026, 12, 30)), (3, date(2027, 1, 1))])
    def test_lists_consecutive_dates_from_the_first(self, days, last):
        dates = build.window_dates(date(2026, 12, 30), days)

        assert dates[0] == date(2026, 12, 30)
        assert dates[-1] == last
        assert len(dates) == days


class TestShippedFiles:
    def test_has_a_file_for_every_cycle(self):
        for cycle in cycles():
            assert (build.OUT / f"{cycle}.json").exists(), cycle

    def test_every_available_page_a_day_names_is_in_the_file(self):
        for cycle in cycles():
            window = shipped(cycle)
            for day in window["days"].values():
                for portion in day["portions"]:
                    if portion.get("book") and portion.get("available"):
                        assert build.page_key(portion) in window["pages"], (cycle, portion)

    @pytest.mark.parametrize("cycle", ["rambam-3", "kitzur-shulchan-arukh", "sefer-hamitzvot"])
    def test_a_shipped_day_and_page_equal_what_the_api_answers(self, cycle):
        window = shipped(cycle)
        day = sorted(window["days"])[0]
        client = TestClient(app)

        answer = client.get("/api/daily", params={"cycle": cycle, "date": day}).json()
        portion = next(p for p in answer["portions"] if p.get("book") and p.get("available"))
        read = client.get(
            "/api/read",
            params={"book": portion["book"], "unit": portion["unit"], "page": portion["page"]},
        ).json()

        assert window["days"][day] == {"portions": answer["portions"]}
        assert window["pages"][build.page_key(portion)] == read
