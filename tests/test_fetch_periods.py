"""Tests for scripts/fetch_periods.py: the period each book was written in."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location(
    "fetch_periods", ROOT / "scripts" / "fetch_periods.py"
)
fetch_periods = importlib.util.module_from_spec(_SPEC)
sys.modules["fetch_periods"] = fetch_periods
_SPEC.loader.exec_module(fetch_periods)


class TestPeriodOf:
    @pytest.mark.parametrize(
        ("year", "period"),
        [
            (100, "sages"),
            (699, "sages"),
            (700, "geonim"),
            (999, "geonim"),
            (1000, "rishonim"),
            (1499, "rishonim"),
            (1500, "achronim"),
            (1799, "achronim"),
            (1800, "modern"),
            (1949, "modern"),
            (1950, "contemporary"),
            (2025, "contemporary"),
        ],
    )
    def test_each_year_falls_in_the_period_that_starts_at_or_before_it(self, year, period):
        assert fetch_periods.period_of(year) == period


class TestCenturyYear:
    @pytest.mark.parametrize(
        ("description", "year"),
        [
            ("13th-century work on ritual slaughter", 1240),
            ("20th-century essay", 1940),
            ("21st-century guide", 2040),
            ("A work of explanations", None),
            ("", None),
        ],
    )
    def test_reads_the_century_a_description_names(self, description, year):
        assert fetch_periods.century_year(description) == year


class TestYearOf:
    @pytest.mark.parametrize(
        ("schema", "year"),
        [
            ({"compDate": [1900, 1920], "era": "RI"}, 1900),
            ({"compDate": 1180}, 1180),
            ({"enShortDesc": "18th-century work", "era": "RI"}, 1740),
            ({"era": "RI"}, 1250),
            ({"era": "AH"}, 1700),
            ({}, None),
            ({"era": "??"}, None),
        ],
    )
    def test_prefers_the_composition_date_then_the_description_then_the_era(self, schema, year):
        assert fetch_periods.year_of(schema) == year


class TestShippedPeriods:
    def test_the_periods_file_is_what_the_catalog_says(self):
        catalog = json.loads((ROOT / "scripts" / "catalog.json").read_text(encoding="utf-8"))
        shipped = json.loads(fetch_periods.PERIODS_FILE.read_text(encoding="utf-8"))
        assert shipped == {entry["id"]: entry["period"] for entry in catalog}

    def test_the_names_match_the_ones_the_app_knows(self):
        from app.books import PERIODS

        assert tuple(name for name, _ in fetch_periods.PERIODS) == PERIODS
