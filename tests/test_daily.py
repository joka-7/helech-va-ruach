"""Tests for app/daily.py, against the committed archives and the exported cycles."""

import contextlib
import gzip
import importlib.util
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.daily import (
    CYCLES,
    DailyDataError,
    DailyStudy,
    NoReadingError,
    UnknownCycleError,
    _chapter,
    _principle_and_seif,
    _siman,
    _span,
    _whole,
)
from app.read_store import SECTIONS_PER_BLOCK, ReadStore

_SPEC = importlib.util.spec_from_file_location(
    "build_dataset", Path(__file__).resolve().parent.parent / "scripts" / "build_dataset.py"
)
build_dataset = importlib.util.module_from_spec(_SPEC)
sys.modules["build_dataset"] = build_dataset
_SPEC.loader.exec_module(build_dataset)

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="module")
def study():
    return DailyStudy(ReadStore(DATA / "read"))


def labels(study, cycle, day):
    return [(p.label_en, p.available) for p in study.day(cycle, day)]


class TestWhole:
    @pytest.mark.parametrize(("value", "expected"), [(7, 7), ("7", 7), (" 12 ", 12)])
    def test_reads_a_number_given_as_a_number_or_as_text(self, value, expected):
        assert _whole(value) == expected

    @pytest.mark.parametrize("value", ["1-21", "x", None, 5.5, True, [1]])
    def test_anything_else_is_an_error(self, value):
        with pytest.raises(DailyDataError):
            _whole(value)


class TestSiman:
    @pytest.mark.parametrize(
        ("position", "bare", "expected"),
        [
            ("30:4", False, 30),
            ("33:E", False, 33),  # "E" is the end of the siman
            ("300", False, None),  # in the Kitzur a bare number is a paragraph of an extra week
            ("300", True, 300),  # in Dirshu it is a whole siman
            ("Klalim", False, None),
            ("", True, None),
        ],
    )
    def test_reads_the_siman_of_a_position(self, position, bare, expected):
        assert _siman(position, bare) == expected


class TestPositions:
    @pytest.mark.parametrize(
        ("value", "expected"), [(9.5, (9, 5)), (1.1, (1, 1)), (10.0, (10, 0)), (3, (3, 0))]
    )
    def test_principle_and_seif_of_a_number_the_export_gives(self, value, expected):
        assert _principle_and_seif(value) == expected

    @pytest.mark.parametrize(
        ("value", "expected"), [(17.3, 17), ("7.2", 7), (5, 5), ("12", 12), (6.1, 6)]
    )
    def test_chapter_of_a_chapter_dot_paragraph_position(self, value, expected):
        assert _chapter(value) == expected

    def test_span_is_inclusive_and_refuses_a_backwards_or_huge_one(self):
        assert list(_span(3, 5)) == [3, 4, 5]
        for first, last in [(5, 3), (1, 500)]:
            with pytest.raises(DailyDataError):
                _span(first, last)


class TestDailyStudyDay:
    @pytest.mark.parametrize(
        ("cycle", "expected"),
        [
            ("rambam-1", [("Mishneh Torah, Ritual Slaughter 3", True)]),
            (
                "rambam-3",
                [
                    ("Mishneh Torah, Creditor and Debtor 19", True),
                    ("Mishneh Torah, Creditor and Debtor 20", True),
                    ("Mishneh Torah, Creditor and Debtor 21", True),
                ],
            ),
            (
                "kitzur-shulchan-arukh",
                [("Kitzur Shulchan Arukh 30", True), ("Kitzur Shulchan Arukh 31", True)],
            ),
            (
                "arukh-hashulchan",
                [
                    ("Arukh HaShulchan, Orach Chaim 388", True),
                    ("Arukh HaShulchan, Orach Chaim 389", True),
                    ("Arukh HaShulchan, Orach Chaim 390", True),
                ],
            ),
            (
                "shemirat-halashon",
                [("Shemirat HaLashon, Book I, The Gate of Remembering 17", True)],
            ),
            (
                "chafetz-chaim",
                [
                    (
                        "Chafetz Chaim, Part One, The Prohibition Against Lashon Hara, "
                        "Principle 10 4",
                        True,
                    )
                ],
            ),
            ("sefer-hamitzvot", [("Sefer HaMitzvot, Negative Commandments 236", True)]),
            ("dirshu-daf-halacha", [("Mishnah Berurah 450", True)]),
            ("tanya-yomi", [("Tanya, Part I; Likkutei Amarim, Approbation 3", True)]),
        ],
    )
    def test_maps_a_days_reading_in_each_cycle_onto_a_page(self, study, cycle, expected):
        assert labels(study, cycle, date(2026, 11, 30)) == expected

    @pytest.mark.parametrize(
        ("day", "expected"),
        [
            (date(2025, 5, 31), "Tanya, Part II; Shaar HaYichud VehaEmunah, Chinukh Katan"),
            (date(2025, 12, 9), "Tanya, Part I; Likkutei Amarim, Title Page"),
            (date(2025, 12, 10), "Tanya, Part I; Likkutei Amarim, Compiler's Foreword"),
        ],
    )
    def test_a_front_section_of_the_tanya_opens_its_own_unit(self, study, day, expected):
        assert labels(study, "tanya-yomi", day) == [(expected, True)]

    def test_a_portion_carries_what_the_reader_needs_to_open_it(self, study):
        (portion,) = study.day("rambam-1", date(2026, 11, 30))
        assert (portion.book, portion.unit, portion.page, portion.available) == (
            "mishneh-torah",
            "משנה תורה, הלכות שחיטה",
            3,
            True,
        )
        assert portion.sefaria_url == "https://www.sefaria.org/Mishneh_Torah,_Ritual_Slaughter.3"
        assert portion.label_he == "משנה תורה, הלכות שחיטה ג"

    def test_a_page_this_edition_lacks_is_listed_unavailable_with_a_link_to_sefaria(self, study):
        # Arukh HaShulchan's Yoreh De'ah here is missing many simanim.
        gaps = [
            p
            for offset in range(2556)
            for p in study.day("arukh-hashulchan", date(2025, 1, 1) + timedelta(offset))
            if not p.available
        ]
        assert gaps
        assert all(p.sefaria_url and p.unit and p.page for p in gaps)

    def test_a_reading_of_a_list_of_mitzvot_opens_each_one(self, study):
        sizes = {
            len(study.day("sefer-hamitzvot", date(2025, 1, 1) + timedelta(n))) for n in range(60)
        }
        assert max(sizes) > 1

    def test_a_part_of_the_cycle_outside_the_book_is_a_note_with_nothing_to_open(self, study):
        notes = [
            p
            for n in range(2556)
            for p in study.day("sefer-hamitzvot", date(2025, 1, 1) + timedelta(n))
            if p.book is None
        ]
        assert notes
        assert all(p.unit is None and p.page is None and not p.available for p in notes)

    def test_the_kitzurs_extra_weeks_are_notes_not_guessed_simanim(self, study):
        (portion,) = study.day("kitzur-shulchan-arukh", date(2027, 3, 11))
        assert (portion.book, portion.unit, portion.label_en) == (None, None, "5–9")

    def test_a_typo_in_the_exports_end_of_a_reading_falls_back_to_its_start(self, study):
        # 2025-07-30 is "123:3" to "1234:3" in the export.
        assert labels(study, "kitzur-shulchan-arukh", date(2025, 7, 30)) == [
            ("Kitzur Shulchan Arukh 123", True)
        ]

    def test_a_list_in_the_introductions_opens_the_block_that_holds_its_first_item(self, study):
        found = {
            p.label_en: p
            for n in range(2556)
            for p in study.day("rambam-1", date(2025, 1, 1) + timedelta(n))
            if "–" in p.label_en
        }
        assert found["Mishneh Torah, Positive Mitzvot 84–166"].page == 2
        assert found["Mishneh Torah, Positive Mitzvot 84–166"].available

    def test_no_reading_before_the_cycle_starts_or_after_it_ends(self, study):
        assert study.last_reading_day("dirshu-daf-halacha") < study.last_day
        with pytest.raises(NoReadingError):
            study.day("dirshu-daf-halacha", date(2030, 1, 1))
        with pytest.raises(NoReadingError):
            study.day("rambam-1", date(1999, 1, 1))

    def test_an_unknown_cycle_is_an_error(self, study):
        with pytest.raises(UnknownCycleError):
            study.day("nope", date(2026, 1, 1))

    @pytest.mark.parametrize("cycle", [cycle.id for cycle in CYCLES])
    def test_every_day_of_the_export_maps_onto_the_books_without_error(self, study, cycle):
        day = study.first_day
        while day <= study.last_day:
            with contextlib.suppress(NoReadingError):
                study.day(cycle, day)
            day += timedelta(1)


class TestDailyStudyMonth:
    def test_lists_each_day_of_the_month_that_has_a_reading(self, study):
        days = study.month("rambam-1", 2026, 11)
        assert [day for day, _ in days] == [date(2026, 11, n) for n in range(1, 31)]
        assert days[29][1] == study.day("rambam-1", date(2026, 11, 30))

    def test_leaves_out_days_the_cycle_has_no_reading_for(self, study):
        last = study.last_reading_day("dirshu-daf-halacha")
        days = study.month("dirshu-daf-halacha", last.year, last.month)
        assert days[-1][0] == last

    def test_a_month_outside_the_cycle_is_empty(self, study):
        assert study.month("rambam-1", 1990, 1) == []

    def test_an_unknown_cycle_is_refused(self, study):
        with pytest.raises(UnknownCycleError):
            study.month("nope", 2026, 11)


class TestDailyStudyStartup:
    def _write(self, path, body):
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            handle.write(json.dumps(body))

    def test_a_missing_file_stops_startup(self, tmp_path):
        with pytest.raises(DailyDataError):
            DailyStudy(ReadStore(DATA / "read"), tmp_path / "missing.json.gz")

    def test_a_file_without_a_cycle_stops_startup(self, tmp_path):
        path = tmp_path / "daily.json.gz"
        self._write(path, {"firstDay": "2025-01-01", "lastDay": "2025-01-02", "cycles": {}})
        with pytest.raises(DailyDataError, match="no cycle"):
            DailyStudy(ReadStore(DATA / "read"), path)

    def test_a_reading_it_cannot_map_is_an_error_not_a_guess(self, tmp_path):
        cycles = {cycle.hebcal: {} for cycle in CYCLES}
        cycles["rambam1"] = {"2025-01-01": {"name": "No Such Laws", "perek": 1}}
        path = tmp_path / "daily.json.gz"
        self._write(path, {"firstDay": "2025-01-01", "lastDay": "2025-01-01", "cycles": cycles})
        with pytest.raises(DailyDataError, match="no unit"):
            DailyStudy(ReadStore(DATA / "read"), path).day("rambam-1", date(2025, 1, 1))


class TestReadingArchiveContract:
    def test_the_apps_block_size_is_the_one_the_builder_cuts_pages_with(self):
        assert SECTIONS_PER_BLOCK == build_dataset.SECTIONS_PER_BLOCK
