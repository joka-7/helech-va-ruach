"""Tests for scripts/build_calendar.py: the calendar months shipped with the page."""

import importlib.util
import json
import sys
from datetime import date
from pathlib import Path

import pytest

from app.daily import DailyStudy
from app.read_store import ReadStore

ROOT = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location(
    "build_calendar", ROOT / "scripts" / "build_calendar.py"
)
build_calendar = importlib.util.module_from_spec(_SPEC)
sys.modules["build_calendar"] = build_calendar
_SPEC.loader.exec_module(build_calendar)


@pytest.fixture(scope="module")
def study():
    return DailyStudy(ReadStore(ROOT / "data" / "read"))


class TestCycleCalendar:
    def test_labels_each_day_with_its_first_portion(self, study):
        days = build_calendar.cycle_calendar(study, "rambam-1")
        first = study.day("rambam-1", date(2026, 11, 30))[0]
        assert days["2026-11-30"] == [first.label_he, first.label_en]

    def test_covers_the_cycle_from_the_first_day_to_its_last_reading(self, study):
        days = build_calendar.cycle_calendar(study, "dirshu-daf-halacha")
        assert min(days) >= study.first_day.isoformat()
        assert max(days) == study.last_reading_day("dirshu-daf-halacha").isoformat()

    def test_an_unknown_cycle_is_refused(self, study):
        with pytest.raises(LookupError):
            build_calendar.cycle_calendar(study, "nope")


class TestShippedFiles:
    @pytest.mark.parametrize(
        "cycle", [c.id for c in DailyStudy(ReadStore(ROOT / "data" / "read")).cycles()]
    )
    def test_each_file_is_what_the_books_give_now(self, study, cycle):
        shipped = (build_calendar.OUT / f"{cycle}.json").read_text(encoding="utf-8")
        assert shipped == build_calendar.render(build_calendar.cycle_calendar(study, cycle)), (
            "rebuild with: python scripts/build_calendar.py"
        )
        assert json.loads(shipped)["days"]


class TestCyclesFile:
    def test_matches_the_cycles_the_api_lists_now(self, study):
        from fastapi.testclient import TestClient

        from app.main import app

        shipped = (build_calendar.OUT / "cycles.json").read_text(encoding="utf-8")
        assert json.loads(shipped) == TestClient(app).get("/api/daily/cycles").json()
        assert shipped == build_calendar.render_cycles(build_calendar.cycles_index(study)), (
            "rebuild with: python scripts/build_calendar.py"
        )
