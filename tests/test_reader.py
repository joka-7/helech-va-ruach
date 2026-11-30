"""Tests for app/reader.py: shaping a page for reading."""

import pytest

from app.read_store import BookInfo, Page, UnitInfo
from app.reader import align_commentary, neighbour, page_json, page_range, section_label


def _unit(he, pages, kind="chapter", license=None):
    return UnitInfo(
        he=he,
        en=he.upper(),
        work_he="ספר",
        work_en="Book",
        sefaria_title="Book, Part" if kind == "block" else "Book",
        citation_scheme="section" if kind == "block" else "chapter",
        version=None,
        license=license,
        page_kind=kind,
        pages=tuple(pages),
    )


def _book(units):
    return BookInfo(
        id="b",
        he="ספר",
        en="Book",
        group="mussar",
        order=0,
        source="https://example.org",
        text_source="Ed",
        license="Public Domain",
        other_licenses=(),
        word_count=1,
        units=tuple(units),
    )


BOOK = _book([_unit("a", [1, 2]), _unit("empty", []), _unit("b", [5, 7])])


class TestNeighbour:
    @pytest.mark.parametrize(
        ("unit", "page", "step", "expected"),
        [
            (0, 1, 1, {"unit": "a", "page": 2}),
            (0, 2, -1, {"unit": "a", "page": 1}),
            (
                0,
                2,
                1,
                {"unit": "b", "page": 5},
            ),  # crosses into the next unit, skipping an empty one
            (2, 5, -1, {"unit": "a", "page": 2}),  # and back to the last page of the one before
            (0, 1, -1, None),  # start of the book
            (2, 7, 1, None),  # end of the book
            (2, 5, 1, {"unit": "b", "page": 7}),  # pages need not be consecutive
        ],
    )
    def test_gives_the_page_on_either_side_or_none_at_the_ends(self, unit, page, step, expected):
        assert neighbour(BOOK, unit, page, step) == expected


class TestPageRange:
    def test_a_chapter_page_is_its_chapter(self):
        assert page_range(_unit("a", [4]), 4, Page(sections=(((4, 1), "x"),))) == (4, 4)

    def test_a_block_page_runs_from_its_first_to_its_last_section(self):
        sections = Page(sections=(((51,), "x"), ((52,), "y"), ((54,), "z")))
        assert page_range(_unit("a", [2], "block"), 2, sections) == (51, 54)


class TestSectionLabel:
    @pytest.mark.parametrize(
        ("kind", "ref", "label"),
        [("chapter", (3, 12), "י״ב"), ("chapter", (3, 1, 2), "א"), ("block", (15,), "ט״ו")],
    )
    def test_is_the_sections_own_number_in_hebrew_numerals(self, kind, ref, label):
        assert section_label(_unit("a", [1], kind), ref) == label


class TestPageJson:
    def test_describes_a_chapter_page_with_citation_link_and_neighbours(self):
        content = Page(sections=(((5, 1), "ראשון"), ((5, 2), "שני")))
        body = page_json(BOOK, 2, 5, content)
        assert body["citation"] == "b ה"
        assert body["citationEn"] == "B 5"
        assert body["sefariaUrl"] == "https://www.sefaria.org/Book.5"
        assert [(s["label"], s["text"]) for s in body["sections"]] == [("א", "ראשון"), ("ב", "שני")]
        assert (body["prev"], body["next"]) == (
            {"unit": "a", "page": 2},
            {"unit": "b", "page": 7},
        )

    def test_a_block_page_cites_its_range_and_links_to_its_first_section(self):
        book = _book([_unit("intro", [1], "block")])
        content = Page(sections=(((1,), "א"), ((3,), "ב")))
        body = page_json(book, 0, 1, content)
        assert body["citation"] == "intro א–ג"
        assert body["citationEn"] == "INTRO 1–3"
        assert body["sefariaUrl"] == "https://www.sefaria.org/Book,_Part.1"

    def test_a_page_from_another_version_is_credited_with_its_own_license(self):
        unit = _unit("a", [1, 2])
        unit = UnitInfo(**{**unit.__dict__, "page_licenses": {2: "CC-BY-SA"}})
        book = _book([unit])
        assert page_json(book, 0, 1, Page(sections=(((1, 1), "x"),)))["license"] == "Public Domain"
        assert page_json(book, 0, 2, Page(sections=(((2, 1), "y"),)))["license"] == "CC-BY-SA"

    @pytest.mark.parametrize(
        ("unit_license", "expected"),
        [(None, "Public Domain"), ("unknown", "unknown")],
    )
    def test_credits_the_units_own_license_or_else_the_books(self, unit_license, expected):
        book = _book([_unit("a", [1], license=unit_license)])
        body = page_json(book, 0, 1, Page(sections=(((1, 1), "x"),)))
        assert body["license"] == expected


class TestAlignCommentary:
    BASE = Page(sections=(((1, 1), "א"), ((1, 2), "ב"), ((1, 4), "ד")))

    def test_puts_each_comment_under_the_section_with_its_number(self):
        comments = Page(
            sections=(
                ((1, 1, 1), "הערה א"),
                ((1, 1, 2), "הערה ב"),
                ((1, 4, 1), "הערה על ד"),
            )
        )
        by_section, unaligned = align_commentary(self.BASE, comments)
        assert by_section == {
            1: [{"label": "א", "text": "הערה א"}, {"label": "ב", "text": "הערה ב"}],
            4: [{"label": "א", "text": "הערה על ד"}],
        }
        assert unaligned == []

    def test_a_comment_on_a_section_the_page_lacks_is_kept_apart_with_its_full_number(self):
        comments = Page(sections=(((1, 3, 2), "על ג"), ((1, 1, 1), "על א")))
        by_section, unaligned = align_commentary(self.BASE, comments)
        assert list(by_section) == [1]
        assert unaligned == [{"label": "ג:ב", "text": "על ג"}]

    def test_a_commentary_not_numbered_by_section_is_all_unaligned(self):
        by_section, unaligned = align_commentary(self.BASE, Page(sections=(((1, 1), "x"),)))
        assert by_section == {}
        assert [item["text"] for item in unaligned] == ["x"]

    def test_a_missing_page_gives_nothing(self):
        assert align_commentary(self.BASE, None) == ({}, [])


class TestAlignCommentaryByMarkers:
    """Where the text marks which comments hang on which section (the Mishnah Berurah)."""

    BASE = Page(
        sections=(((1, 1), "א"), ((1, 2), "ב"), ((1, 3), "ג")),
        notes={0: {"mb": (1, 2)}, 2: {"mb": (3,)}},
    )
    COMMENTS = Page(
        sections=(((1, 1), "הערה 1"), ((1, 2), "הערה 2"), ((1, 3), "הערה 3"), ((1, 4), "הערה 4"))
    )

    def test_puts_each_comment_under_the_section_whose_marker_names_it(self):
        by_section, unaligned = align_commentary(self.BASE, self.COMMENTS, "mb")
        assert by_section == {
            1: [{"label": "א", "text": "הערה 1"}, {"label": "ב", "text": "הערה 2"}],
            3: [{"label": "ג", "text": "הערה 3"}],
        }
        assert unaligned == [{"label": "ד", "text": "הערה 4"}]  # no marker names it

    def test_a_commentary_the_page_has_no_markers_for_is_aligned_by_number_instead(self):
        base = Page(sections=(((1, 1), "א"), ((1, 2), "ב")), notes={0: {"other": (1,)}})
        comments = Page(sections=(((1, 2, 1), "על ב"),))
        by_section, unaligned = align_commentary(base, comments, "mb")
        assert by_section == {2: [{"label": "א", "text": "על ב"}]}
        assert unaligned == []

    def test_a_comment_marked_in_two_places_goes_under_the_first(self):
        base = Page(
            sections=(((1, 1), "א"), ((1, 2), "ב")), notes={0: {"mb": (1,)}, 1: {"mb": (1,)}}
        )
        by_section, _ = align_commentary(base, Page(sections=(((1, 1), "x"),)), "mb")
        assert list(by_section) == [1]
