"""Tests for scripts/build_dataset.py: the pure helpers, not the network fetches."""

import importlib.util
import json
import sys
import zipfile
from pathlib import Path
from typing import ClassVar

import pytest

from app.citation import CITATION_SCHEMES

_SPEC = importlib.util.spec_from_file_location(
    "build_dataset", Path(__file__).resolve().parent.parent / "scripts" / "build_dataset.py"
)
build_dataset = importlib.util.module_from_spec(_SPEC)
sys.modules["build_dataset"] = build_dataset  # @dataclass looks its module up here
_SPEC.loader.exec_module(build_dataset)


class TestCleanSegment:
    @pytest.mark.parametrize(
        ("raw", "cleaned"),
        [
            ("שלום עולם", "שלום עולם"),
            ("א<br>ב", "א ב"),  # a line break must not fuse the words around it
            ("<strong><big>משנה:</big></strong> טקסט", "משנה: טקסט"),
            ('<i data-commentator="Be\'er HaGolah" data-order="1"></i>שלום', "שלום"),
            ("א   ב\n\tג", "א ב ג"),
            ("א &lt;ב&gt; ג", "א <ב> ג"),  # escaped brackets become text, not markup
            ("&lt;i&gt;x", "<i>x"),  # unescaped after the tags are stripped
            (
                'שלום<sup class="footnote-marker">1</sup>'
                '<i class="footnote">הערה <b>זרה</b></i> עולם',
                "שלום עולם",
            ),  # the note's text is not the work's text
        ],
    )
    def test_strips_markup_footnotes_and_unescapes_entities(self, raw, cleaned):
        assert build_dataset.clean_segment(raw) == cleaned


class TestVersionFile:
    @pytest.mark.parametrize(
        ("version", "file_name"),
        [
            ("Torat Emet 357", "Torat%20Emet%20357.json"),
            # Sefaria drops the colon from the file name it writes.
            (
                "Maginei Eretz: Shulchan Aruch, 1893",
                "Maginei%20Eretz%20Shulchan%20Aruch%2C%201893.json",
            ),
            ("What? Edition", "What%20Edition.json"),
        ],
    )
    def test_names_the_file_as_the_export_writes_it(self, version, file_name):
        assert build_dataset.version_file(version) == file_name


class TestTextDepth:
    @pytest.mark.parametrize(
        ("text", "depth"),
        [
            ("abc", 0),
            (["a", "b"], 1),
            ([["a"], ["b", "c"]], 2),
            ([[["a"]]], 3),
            ([], 1),
            ([[], ["a"]], 2),  # an empty chapter does not hide the depth below it
        ],
    )
    def test_counts_list_levels_above_the_first_string(self, text, depth):
        assert build_dataset.text_depth(text) == depth

    def test_rejects_anything_that_is_not_nested_lists_of_text(self):
        with pytest.raises(ValueError):
            build_dataset.text_depth([{"a": "b"}])


class TestWalkSections:
    def test_yields_one_based_refs_and_keeps_indices_across_gaps(self):
        text = [["a", ""], [], ["b"]]
        assert list(build_dataset.walk_sections(text, 2)) == [((1, 1), "a"), ((3, 1), "b")]

    def test_three_levels(self):
        assert list(build_dataset.walk_sections([[["x"]]], 3)) == [((1, 1, 1), "x")]

    @pytest.mark.parametrize(
        ("text", "arity"),
        [(["a"], 2), ([["a"]], 1), ([{"k": "v"}], 1)],
    )
    def test_rejects_text_that_is_not_nested_as_expected(self, text, arity):
        with pytest.raises(ValueError):
            list(build_dataset.walk_sections(text, arity))


SCHEMA = {
    "heTitle": "טור",
    "enTitle": "Tur",
    "nodes": [
        {
            "heTitle": "אורח חיים",
            "enTitle": "Orach Chayim",
            "nodes": [
                {"heTitle": "הקדמה", "enTitle": "Introduction"},
                {"heTitle": "", "enTitle": ""},
            ],
        }
    ],
}
TEXT = {"Orach Chayim": {"Introduction": ["פתיחה"], "": [["סימן", "שני"]]}}


class TestSchemaUnits:
    def test_every_leaf_is_a_unit_titled_by_its_named_ancestors(self):
        units = list(build_dataset.schema_units(SCHEMA, TEXT, [], []))
        assert [(u.en, u.he) for u in units] == [
            ("Tur, Orach Chayim, Introduction", "טור, אורח חיים, הקדמה"),
            ("Tur, Orach Chayim", "טור, אורח חיים"),  # the unnamed body adds no title
        ]

    def test_a_text_with_no_parts_is_one_unit_titled_as_the_work(self):
        node = {"heTitle": "הכוזרי", "enTitle": "Kuzari"}
        (unit,) = build_dataset.schema_units(node, [["x"]], [], [])
        assert (unit.en, unit.he, unit.text) == ("Kuzari", "הכוזרי", [["x"]])

    def test_a_part_missing_from_the_text_is_skipped_when_asked(self):
        units = list(
            build_dataset.schema_units(
                SCHEMA, {"Orach Chayim": {"": [["x"]]}}, [], [], lenient=True
            )
        )
        assert [u.en for u in units] == ["Tur, Orach Chayim"]

    def test_a_part_missing_from_the_text_is_an_error(self):
        with pytest.raises(ValueError, match="Introduction"):
            list(build_dataset.schema_units(SCHEMA, {"Orach Chayim": {"": []}}, [], []))

    def test_parts_in_a_text_that_is_not_keyed_by_part_is_an_error(self):
        with pytest.raises(ValueError):
            list(build_dataset.schema_units(SCHEMA, ["x"], [], []))


class TestMissingParts:
    def test_names_the_schema_leaves_no_unit_was_built_for(self):
        built = ["Tur, Orach Chayim, Introduction"]
        assert build_dataset.missing_parts(SCHEMA, built) == ["Tur, Orach Chayim"]

    def test_a_leaf_built_counts_whatever_its_title_starts_like(self):
        built = ["Tur, Orach Chayim, Introduction", "Tur, Orach Chayim"]
        assert build_dataset.missing_parts(SCHEMA, built) == []


class TestSplitDeep:
    # volume > gate > section > paragraph
    DEEP: ClassVar[list[object]] = [[[["א", "ב"], ["ג"]]], [], [[["ד"]], [["ה"]]]]

    def test_a_text_the_schemes_can_hold_is_left_whole(self):
        unit = build_dataset.Unit("ספר", "B", [["x"]])
        assert list(build_dataset.split_deep(unit, ["Volume"])) == [unit]

    def test_a_deeper_text_becomes_one_unit_per_part_of_each_extra_level_skipping_empty_ones(self):
        unit = build_dataset.Unit("ספר", "B", self.DEEP)
        found = build_dataset.split_deep(unit, ["Volume", "Gate", "Section", "Paragraph"])
        assert [(u.en, u.he, u.text) for u in found] == [
            ("B, Volume 1, Gate 1", "ספר, כרך א, שער א", [["א", "ב"], ["ג"]]),
            ("B, Volume 3, Gate 1", "ספר, כרך ג, שער א", [["ד"]]),
            ("B, Volume 3, Gate 2", "ספר, כרך ג, שער ב", [["ה"]]),
        ]

    def test_each_part_is_linked_to_sefaria_by_its_numbers_in_the_whole_text(self):
        unit = build_dataset.Unit("ספר", "B", self.DEEP)
        found = build_dataset.split_deep(unit, ["Volume", "Gate", "Section", "Paragraph"])
        assert [u.sefaria for u in found] == ["B.1.1", "B.3.1", "B.3.2"]

    def test_a_schema_leafs_parts_remember_the_leaf(self):
        node = {
            "heTitle": "ספר",
            "enTitle": "B",
            "sectionNames": ["Volume", "Gate", "Section", "Paragraph"],
        }
        assert {u.leaf for u in build_dataset.schema_units(node, self.DEEP, [], [])} == {"B"}

    def test_a_level_it_has_no_hebrew_name_for_is_an_error(self):
        unit = build_dataset.Unit("ספר", "B", self.DEEP)
        with pytest.raises(ValueError, match="Chapter"):
            list(build_dataset.split_deep(unit, ["Chapter", "Gate"]))

    def test_a_deep_text_without_names_for_its_extra_levels_is_an_error(self):
        unit = build_dataset.Unit("ספר", "B", self.DEEP)
        with pytest.raises(ValueError, match="section names"):
            list(build_dataset.split_deep(unit, []))

    def test_a_schema_leaf_is_split_by_its_section_names(self):
        node = {
            "heTitle": "ספר",
            "enTitle": "B",
            "sectionNames": ["Volume", "Gate", "Section", "Paragraph"],
        }
        units = list(build_dataset.schema_units(node, self.DEEP, [], []))
        assert [u.en for u in units] == [
            "B, Volume 1, Gate 1",
            "B, Volume 3, Gate 1",
            "B, Volume 3, Gate 2",
        ]


class TestHebrewNumeral:
    @pytest.mark.parametrize(
        ("number", "letters"), [(1, "א"), (11, "יא"), (15, "טו"), (16, "טז"), (30, "ל")]
    )
    def test_writes_a_number_in_hebrew_letters(self, number, letters):
        assert build_dataset.hebrew_numeral(number) == letters


class TestBuildUnit:
    def test_shapes_a_unit_with_its_scheme_and_cleaned_segments(self):
        unit = build_dataset.Unit("כוזרי", "Kuzari", [["א<br>ב", ""], ["ג"]])
        entry = build_dataset.build_unit(unit, "הכוזרי", "Kuzari")
        assert entry == {
            "he": "כוזרי",
            "en": "Kuzari",
            "sefariaTitle": "Kuzari",
            "work": "Kuzari",
            "workHe": "הכוזרי",
            "citationScheme": "chapter",
            "sections": [
                {"ref": [1, 1], "segments": ["א ב"]},
                {"ref": [2, 1], "segments": ["ג"]},
            ],
        }

    @pytest.mark.parametrize(
        ("text", "scheme"),
        [(["a"], "section"), ([["a"]], "chapter"), ([[["a"]]], "chapter-segment")],
    )
    def test_names_a_scheme_the_app_knows_for_each_depth(self, text, scheme):
        entry = build_dataset.build_unit(build_dataset.Unit("ה", "E", text), "ה", "E")
        assert entry["citationScheme"] == scheme
        assert scheme in CITATION_SCHEMES

    @pytest.mark.parametrize("text", [[], [[]], [" "], [["<br>"]]])
    def test_a_unit_with_no_text_is_left_out(self, text):
        assert build_dataset.build_unit(build_dataset.Unit("ה", "E", text), "ה", "E") is None

    def test_rejects_numbering_deeper_than_the_schemes_cover(self):
        with pytest.raises(ValueError, match="4 levels"):
            build_dataset.build_unit(build_dataset.Unit("ה", "E", [[[["a"]]]]), "ה", "E")


class TestFindLeaf:
    CONTENTS: ClassVar[list[dict[str, object]]] = [
        {"category": "Halakhah", "contents": [{"title": "Tur", "categories": ["Halakhah"]}]},
        {"title": "Kuzari", "categories": ["Jewish Thought"]},
        {"category": "A", "contents": [{"title": "Twin"}]},
        {"category": "B", "contents": [{"title": "Twin"}]},
    ]

    def test_finds_a_text_nested_in_categories(self):
        assert build_dataset.find_leaf(self.CONTENTS, "Tur")["categories"] == ["Halakhah"]

    @pytest.mark.parametrize("title", ["Missing", "Twin"])
    def test_a_missing_or_ambiguous_title_is_an_error(self, title):
        with pytest.raises(KeyError):
            build_dataset.find_leaf(self.CONTENTS, title)


class TestPickVersion:
    CANDIDATES: ClassVar[list[tuple[str, str | None, int]]] = [
        ("Wikisource", "CC-BY-SA", 1000),
        ("Torat Emet", "Public Domain", 900),
        ("Odd", "unknown", 1000),
    ]
    PREFERENCE = ("Public Domain", "CC-BY-SA", "unknown")

    def test_prefers_the_earlier_license_whatever_the_listed_order(self):
        assert build_dataset.pick_version(self.CANDIDATES, self.PREFERENCE, None) == (
            "Torat Emet",
            "Public Domain",
        )

    def test_a_version_with_far_less_text_does_not_win_on_its_license(self):
        candidates = [("Fragment", "Public Domain", 700), ("Whole", "CC-BY", 85000)]
        preference = ("Public Domain", "CC-BY")
        assert build_dataset.pick_version(candidates, preference, None) == ("Whole", "CC-BY")

    def test_a_version_with_just_over_half_the_text_still_counts(self):
        candidates = [("Slightly less", "Public Domain", 510), ("Whole", "CC-BY", 1000)]
        preference = ("Public Domain", "CC-BY")
        assert build_dataset.pick_version(candidates, preference, None)[0] == "Slightly less"

    def test_an_explicit_version_wins_over_the_preference_and_the_size(self):
        assert build_dataset.pick_version(self.CANDIDATES, self.PREFERENCE, "Wikisource") == (
            "Wikisource",
            "CC-BY-SA",
        )
        candidates = [("Fragment", "Public Domain", 5), ("Whole", "CC-BY", 1000)]
        assert build_dataset.pick_version(candidates, ("Public Domain", "CC-BY"), "Fragment") == (
            "Fragment",
            "Public Domain",
        )

    def test_a_license_outside_the_preference_is_not_allowed(self):
        with pytest.raises(ValueError, match="license"):
            build_dataset.pick_version([("Odd", "unknown", 10)], ("Public Domain",), None)

    def test_an_explicit_version_must_exist_and_be_allowed(self):
        with pytest.raises(ValueError, match="Missing"):
            build_dataset.pick_version(self.CANDIDATES, self.PREFERENCE, "Missing")
        with pytest.raises(ValueError, match="license"):
            build_dataset.pick_version(self.CANDIDATES, ("Public Domain",), "Wikisource")


class TestRawWordCount:
    @pytest.mark.parametrize(
        ("text", "count"),
        [("א ב ג", 3), (["א ב", ["ג"]], 3), ({"x": ["א"], "y": "ב ג"}, 3), ([], 0), ("", 0)],
    )
    def test_counts_the_words_in_any_nesting(self, text, count):
        assert build_dataset.raw_word_count(text) == count


class TestCategoryLeaves:
    CONTENTS: ClassVar[list[dict[str, object]]] = [
        {
            "category": "Halakhah",
            "contents": [
                {
                    "category": "Mishneh Torah",
                    "contents": [
                        {
                            "category": "Sefer Madda",
                            "heCategory": "ספר המדע",
                            "contents": [{"title": "MT, A", "categories": ["x"]}],
                        },
                        {
                            "category": "Commentary",
                            "contents": [{"title": "Kesef Mishneh"}],
                        },
                        {"title": "MT, Intro", "categories": ["y"]},
                    ],
                }
            ],
        }
    ]

    def test_gives_each_text_with_the_category_that_holds_it(self):
        found = build_dataset.category_leaves(
            self.CONTENTS, ("Halakhah", "Mishneh Torah"), ("Commentary",)
        )
        assert [(leaf["title"], he, en) for leaf, he, en in found] == [
            ("MT, A", "ספר המדע", "Sefer Madda"),
            ("MT, Intro", None, None),
        ]

    def test_a_missing_path_is_an_error(self):
        with pytest.raises(KeyError):
            build_dataset.category_leaves(self.CONTENTS, ("Nope",), ())


class TestFillMissingPages:
    def _unit(self, pages, license="Public Domain", scheme="chapter", prefix="base"):
        return {
            "citationScheme": scheme,
            "license": license,
            "version": prefix,
            "sections": [{"ref": [page, 1], "segments": [f"{prefix} {page}"]} for page in pages],
        }

    def test_adds_only_the_pages_the_unit_lacks_in_reading_order(self):
        base = self._unit([1, 4])
        extra = self._unit([1, 2, 3], license="CC-BY-SA", prefix="extra")
        build_dataset.fill_missing_pages(base, extra, "other")
        assert [section["ref"][0] for section in base["sections"]] == [1, 2, 3, 4]
        # A page the unit already has keeps its own text, not the other version's.
        assert [section["segments"][0] for section in base["sections"]] == [
            "base 1",
            "extra 2",
            "extra 3",
            "base 4",
        ]

    def test_the_pages_it_adds_keep_their_own_license_and_version(self):
        base = self._unit([1, 4])
        build_dataset.fill_missing_pages(base, self._unit([2, 3], license="CC-BY-SA"), "other")
        assert base["pageLicenses"] == {"2": "CC-BY-SA", "3": "CC-BY-SA"}
        assert base["alsoFrom"] == ["other"]

    def test_a_page_under_the_units_own_license_is_not_marked(self):
        base = self._unit([1])
        build_dataset.fill_missing_pages(base, self._unit([2]), "other")
        assert "pageLicenses" not in base
        assert base["alsoFrom"] == ["other"]

    def test_nothing_is_added_when_the_unit_already_has_every_page(self):
        base = self._unit([1, 2])
        build_dataset.fill_missing_pages(base, self._unit([1, 2], license="CC-BY-SA"), "other")
        assert "alsoFrom" not in base
        assert len(base["sections"]) == 2

    def test_a_unit_cited_differently_is_left_alone(self):
        base = self._unit([1])
        extra = {
            "citationScheme": "section",
            "license": "unknown",
            "sections": [{"ref": [9], "segments": ["x"]}],
        }
        build_dataset.fill_missing_pages(base, extra, "other")
        assert len(base["sections"]) == 1


class TestHebrewLabel:
    @pytest.mark.parametrize(
        ("label", "number"),
        [("א", 1), ("י", 10), ("יא", 11), ("טו", 15), ("קכ", 120), ("תק", 500), ("ך", 20), ("", 0)],
    )
    def test_reads_a_hebrew_numeral_label(self, label, number):
        assert build_dataset.hebrew_label(label) == number


class TestPlaceBySeifTag:
    @staticmethod
    def unit(rows):
        return {"en": "K", "sections": [{"ref": ref, "segments": [text]} for ref, text in rows]}

    def test_puts_each_comment_under_the_seif_its_tag_names_and_keeps_its_own_number(self):
        unit = self.unit(
            [
                ([1, 1, 1], "א) [סעיף א'] ראשון"),
                ([1, 2, 1], "ב) שם שני"),
                ([1, 3, 1], "ג) [סעיף ג'] שלישי"),
                ([2, 1, 1], "א) [סעיף ב'] אחר"),
            ]
        )
        build_dataset.place_by_seif_tag(unit)
        assert [(s["ref"], s["segments"]) for s in unit["sections"]] == [
            ([1, 1, 1], ["ראשון"]),
            ([1, 1, 2], ["שם שני"]),
            ([1, 3, 3], ["שלישי"]),
            ([2, 2, 1], ["אחר"]),
        ]

    def test_refuses_a_comment_before_any_tag_in_its_chapter(self):
        unit = self.unit([([1, 1, 1], "א) בלי תג"), ([1, 2, 1], "ב) [סעיף א'] אחר")])
        with pytest.raises(ValueError, match="before any seif tag"):
            build_dataset.place_by_seif_tag(unit)


class TestPlaceWholeChapter:
    def test_numbers_the_comments_of_each_chapter_under_its_one_section(self):
        unit = {
            "sections": [
                {"ref": [1, 1, 1], "segments": ["a"]},
                {"ref": [1, 2, 1], "segments": ["b"]},
                {"ref": [1, 2, 2], "segments": ["c"]},
                {"ref": [3, 1, 1], "segments": ["d"]},
            ]
        }
        build_dataset.place_whole_chapter(unit)
        assert [s["ref"] for s in unit["sections"]] == [[1, 1, 1], [1, 1, 2], [1, 1, 3], [3, 1, 1]]


class TestExtractNotes:
    MARKERS: ClassVar[dict[str, str]] = {"Mishnah Berurah": "mishnah-berurah"}

    def test_reads_the_numbers_of_a_commentarys_markers_in_order(self):
        raw = (
            'יתגבר <i data-commentator="Mishnah Berurah" data-label="א"></i>כארי '
            '<i data-commentator="Mishnah Berurah" data-label="ב"></i>לעמוד'
        )
        assert build_dataset.extract_notes(raw, self.MARKERS) == {"mishnah-berurah": [1, 2]}

    def test_reads_a_marker_whose_opening_quote_is_missing(self):
        raw = '<i data-commentator=Mishnah Berurah" data-label="יב"></i>x'
        assert build_dataset.extract_notes(raw, self.MARKERS) == {"mishnah-berurah": [12]}

    def test_ignores_commentators_that_are_not_books_here(self):
        raw = (
            '<i data-commentator="Turei Zahav" data-order="1"></i>x'
            '<i data-commentator="Mishnah Berurah" data-label="ג"></i>'
        )
        assert build_dataset.extract_notes(raw, self.MARKERS) == {"mishnah-berurah": [3]}

    def test_reads_a_marker_that_has_only_a_number(self):
        markers = {"Turei Zahav": "turei-zahav"}
        raw = '<i data-commentator="Turei Zahav" data-order="7"></i>x'
        assert build_dataset.extract_notes(raw, markers) == {"turei-zahav": [7]}

    def test_a_label_wins_over_a_number_where_a_marker_has_both(self):
        markers = {"Be'er HaGolah": "bh"}
        raw = '<i data-commentator="Be\'er HaGolah" data-label="ב" data-order="2"></i>'
        assert build_dataset.extract_notes(raw, markers) == {"bh": [2]}

    def test_several_commentaries_markers_in_one_segment_are_kept_apart(self):
        markers = {"Turei Zahav": "tz", "Magen Avraham": "ma"}
        raw = (
            '<i data-commentator="Turei Zahav" data-order="1"></i>'
            '<i data-commentator="Magen Avraham" data-order="3"></i>x'
            '<i data-commentator="Turei Zahav" data-order="2"></i>'
        )
        assert build_dataset.extract_notes(raw, markers) == {"tz": [1, 2], "ma": [3]}

    @pytest.mark.parametrize("raw", ["", "plain text", '<i data-commentator="Turei Zahav"></i>x'])
    def test_nothing_to_report_without_a_marker_of_ours(self, raw):
        assert build_dataset.extract_notes(raw, self.MARKERS) == {}


class TestBuildUnitNotes:
    def test_a_section_keeps_the_notes_found_in_its_text(self):
        marked = 'א <i data-commentator="Mishnah Berurah" data-label="ב"></i>ב'
        unit = build_dataset.Unit("ה", "E", [[marked, "בלי"]])
        entry = build_dataset.build_unit(unit, "ה", "E", {"Mishnah Berurah": "mb"})
        assert entry["sections"][0]["notes"] == {"mb": [2]}
        assert "notes" not in entry["sections"][1]
        assert entry["sections"][0]["segments"] == ["א ב"]  # the marker is not in the text

    def test_without_markers_to_look_for_no_notes_are_kept(self):
        marked = '<i data-commentator="Mishnah Berurah" data-label="א"></i>x'
        entry = build_dataset.build_unit(build_dataset.Unit("ה", "E", [[marked]]), "ה", "E")
        assert "notes" not in entry["sections"][0]


class TestWriteDataset:
    def test_the_search_dataset_leaves_the_notes_out(self, tmp_path):
        dataset = {
            "unitCount": 1,
            "wordCount": 1,
            "units": [{"sections": [{"ref": [1, 1], "segments": ["א"], "notes": {"mb": [1]}}]}],
        }
        path = tmp_path / "x.json.gz"
        build_dataset.write_dataset(path, dataset)
        written = build_dataset.read_dataset(path)
        assert written["units"][0]["sections"] == [{"ref": [1, 1], "segments": ["א"]}]
        assert "notes" in dataset["units"][0]["sections"][0]  # the archive still gets them


class TestCommentsOn:
    @pytest.mark.parametrize(
        ("title", "expected"),
        [
            (
                "Kessef Mishneh on Mishneh Torah, Foundations of the Torah",
                "Mishneh Torah, Foundations of the Torah",
            ),
            ("Hasagot HaRa'avad on Mishneh Torah, Sabbath", "Mishneh Torah, Sabbath"),
            (
                "Notes on a Work on Mishneh Torah, X",
                "a Work on Mishneh Torah, X",
            ),  # the first " on "
            ("Kessef Mishneh", None),
            ("", None),
        ],
    )
    def test_reads_the_unit_a_commentary_unit_is_on_from_its_title(self, title, expected):
        assert build_dataset.comments_on(title) == expected

    def test_a_catalog_entry_may_say_how_its_comments_are_marked_in_the_text(self):
        entry = {
            **TestSpecFromEntry.ENTRY,
            "commentaryOn": "sa",
            "marker": "Mishnah Berurah",
            "commentsOn": {"Mishnah Berurah": "Shulchan Arukh, Orach Chayim"},
        }
        spec = build_dataset.spec_from_entry(entry)
        assert spec.marker == "Mishnah Berurah"
        assert spec.units_on == {"Mishnah Berurah": "Shulchan Arukh, Orach Chayim"}

    def test_a_catalog_entry_may_name_the_book_it_comments_on(self):
        entry = {**TestSpecFromEntry.ENTRY, "commentaryOn": "mishneh-torah"}
        assert build_dataset.spec_from_entry(entry).commentary_on == "mishneh-torah"
        assert build_dataset.spec_from_entry(TestSpecFromEntry.ENTRY).commentary_on is None

    def test_every_commentary_in_the_catalog_names_a_book_that_is_in_it(self):
        specs = build_dataset.SPECS
        for spec in specs.values():
            assert spec.commentary_on is None or spec.commentary_on in specs
            assert spec.group != "commentary" or spec.commentary_on is not None
            assert spec.marker is None or spec.commentary_on is not None


class TestSourceOf:
    def test_lists_each_version_once_in_the_order_first_used(self):
        units = [{"version": "A"}, {"version": "B"}, {"version": "A"}]
        assert build_dataset.source_of(units) == "A, B"

    def test_ignores_stray_spaces_so_one_version_is_not_listed_twice(self):
        units = [{"version": "Torat Emet 363"}, {"version": "Torat Emet 363 "}, {"version": " X"}]
        assert build_dataset.source_of(units) == "Torat Emet 363, X"


class TestOtherLicenses:
    def test_lists_the_licenses_that_differ_from_the_books_own(self):
        units = [{"license": "CC-BY-SA"}, {}, {"license": "unknown"}, {"license": "CC-BY-SA"}]
        assert build_dataset.other_licenses(units) == ["CC-BY-SA", "unknown"]

    def test_none_when_every_unit_has_the_books_license(self):
        assert build_dataset.other_licenses([{}, {}]) == []

    def test_counts_the_licenses_of_single_pages_too(self):
        units = [{"pageLicenses": {"2": "CC-BY-SA", "3": "unknown"}}, {"license": "unknown"}]
        assert build_dataset.other_licenses(units) == ["CC-BY-SA", "unknown"]


class TestSpecFromEntry:
    ENTRY: ClassVar[dict[str, object]] = {
        "id": "b",
        "he": "ב",
        "en": "B",
        "group": "mussar",
        "licensePreference": ["Public Domain"],
        "texts": ["B"],
    }

    def test_fills_the_defaults_a_catalog_entry_leaves_out(self):
        spec = build_dataset.spec_from_entry(self.ENTRY)
        assert (spec.license, spec.text_source, spec.searchable, spec.output) == (
            None,
            "",
            False,
            "b.json.gz",
        )

    def test_reads_the_seif_tag_flag(self):
        assert build_dataset.spec_from_entry({**self.ENTRY, "seifTags": True}).seif_tags is True

    def test_reads_the_period(self):
        assert (
            build_dataset.spec_from_entry({**self.ENTRY, "period": "rishonim"}).period == "rishonim"
        )

    def test_reads_the_parts_a_work_may_lack(self):
        spec = build_dataset.spec_from_entry({**self.ENTRY, "missingParts": ["B, Gifting"]})
        assert spec.missing_parts == ("B, Gifting",)

    def test_reads_the_whole_chapter_flag(self):
        spec = build_dataset.spec_from_entry({**self.ENTRY, "wholeChapter": True})
        assert spec.whole_chapter is True

    def test_reads_versions_as_tuples(self):
        spec = build_dataset.spec_from_entry({**self.ENTRY, "versions": {"B": ["x", "y"]}})
        assert spec.versions == {"B": ("x", "y")}

    @pytest.mark.parametrize(
        ("entry", "message"),
        [
            ({**ENTRY, "typo": 1}, "unknown catalog keys"),
            ({k: v for k, v in ENTRY.items() if k != "he"}, "lacks"),
        ],
    )
    def test_rejects_a_malformed_entry(self, entry, message):
        with pytest.raises(ValueError, match=message):
            build_dataset.spec_from_entry(entry)


class TestLoadSpecs:
    def test_keeps_the_catalogs_order(self, tmp_path):
        path = tmp_path / "catalog.json"
        entries = [
            {**TestSpecFromEntry.ENTRY, "id": "z"},
            {**TestSpecFromEntry.ENTRY, "id": "a"},
        ]
        path.write_text(json.dumps(entries))
        assert list(build_dataset.load_specs(path)) == ["z", "a"]

    def test_rejects_a_book_listed_twice(self, tmp_path):
        path = tmp_path / "catalog.json"
        path.write_text(json.dumps([TestSpecFromEntry.ENTRY, TestSpecFromEntry.ENTRY]))
        with pytest.raises(ValueError, match="twice"):
            build_dataset.load_specs(path)


class TestMainLicense:
    def test_is_the_license_most_of_the_words_are_under(self):
        units = [
            {"license": "CC-BY-SA", "sections": [{"segments": ["א ב ג"]}]},
            {"license": "Public Domain", "sections": [{"segments": ["א ב ג ד ה"]}]},
            {"license": "CC-BY-SA", "sections": [{"segments": ["א"]}]},
        ]
        assert build_dataset.main_license(units) == "Public Domain"


class TestSplitPages:
    def test_a_chaptered_unit_is_read_a_chapter_at_a_time(self):
        unit = {
            "citationScheme": "chapter",
            "sections": [
                {"ref": [1, 1], "segments": ["א"]},
                {"ref": [1, 2], "segments": ["ב"]},
                {"ref": [3, 1], "segments": ["ג"]},
            ],
        }
        assert build_dataset.split_pages(unit) == {
            1: [[[1, 1], "א"], [[1, 2], "ב"]],
            3: [[[3, 1], "ג"]],
        }

    def test_a_unit_cited_by_one_number_is_read_in_blocks(self):
        unit = {
            "citationScheme": "section",
            "sections": [{"ref": [n], "segments": [str(n)]} for n in (1, 50, 51, 120)],
        }
        pages = build_dataset.split_pages(unit)
        assert {page: [ref[0] for ref, _ in rows] for page, rows in pages.items()} == {
            1: [1, 50],
            2: [51],
            3: [120],
        }

    def test_joins_a_sections_segments(self):
        unit = {"citationScheme": "chapter", "sections": [{"ref": [1, 1], "segments": ["א", "ב"]}]}
        assert build_dataset.split_pages(unit) == {1: [[[1, 1], "א ב"]]}


class TestWriteReadArchive:
    DATASET: ClassVar[dict[str, object]] = {
        "source": "https://example.org",
        "textSource": "Ed",
        "license": "Public Domain",
        "otherLicenses": ["unknown"],
        "wordCount": 3,
        "units": [
            {
                "he": "ספר, הקדמה",
                "en": "B, Intro",
                "workHe": "ספר",
                "work": "B",
                "sefariaTitle": "B, Intro",
                "citationScheme": "section",
                "version": "v1",
                "license": "unknown",
                "sections": [{"ref": [1], "segments": ["א"]}],
            },
            {
                "he": "ספר",
                "en": "B",
                "workHe": "ספר",
                "work": "B",
                "sefariaTitle": "B",
                "citationScheme": "chapter",
                "version": "v1",
                "sections": [
                    {"ref": [1, 1], "segments": ["ב"]},
                    {"ref": [2, 1], "segments": ["ג"]},
                ],
            },
        ],
    }

    def test_writes_a_header_and_one_member_per_page(self, tmp_path):
        spec = build_dataset.spec_from_entry(TestSpecFromEntry.ENTRY)
        path = tmp_path / "read" / "b.zip"
        build_dataset.write_read_archive(path, self.DATASET, spec, 4)
        with zipfile.ZipFile(path) as archive:
            assert sorted(archive.namelist()) == ["0/1.json", "1/1.json", "1/2.json", "header.json"]
            header = json.loads(archive.read("header.json"))
            page = json.loads(archive.read("1/2.json"))
        assert (header["id"], header["group"], header["order"], header["license"]) == (
            "b",
            "mussar",
            4,
            "Public Domain",
        )
        assert [(u["pageKind"], u["pages"]) for u in header["units"]] == [
            ("block", [1]),
            ("chapter", [1, 2]),
        ]
        assert header["commentaryOn"] is None
        assert header["units"][0]["license"] == "unknown"
        assert "license" not in header["units"][1]
        assert page == {"sections": [[[2, 1], "ג"]]}


class TestCountWords:
    def test_counts_words_in_every_segment_of_every_unit(self):
        units = [
            {"sections": [{"segments": ["א ב", "ג"]}]},
            {"sections": [{"segments": ["ד ה ו"]}]},
        ]
        assert build_dataset.count_words(units) == 6


class TestSpecs:
    def test_a_named_version_list_is_a_tuple_so_its_order_cannot_change(self):
        for spec in build_dataset.SPECS.values():
            assert all(isinstance(v, tuple) and v for v in spec.versions.values())

    def test_every_spec_names_its_texts_or_a_category_not_both(self):
        for spec in build_dataset.SPECS.values():
            assert bool(spec.texts) != bool(spec.category)

    def test_a_books_own_license_when_given_is_one_it_allows(self):
        for spec in build_dataset.SPECS.values():
            assert spec.license is None or spec.license in spec.license_preference

    def test_every_book_is_in_a_group_the_app_knows(self):
        from app.books import GROUPS

        assert {spec.group for spec in build_dataset.SPECS.values()} <= set(GROUPS)

    def test_the_searchable_books_are_the_ones_the_app_can_search(self):
        from app.books import KNOWN_BOOKS

        searchable = {spec.id for spec in build_dataset.SPECS.values() if spec.searchable}
        assert searchable == {book.id for book in KNOWN_BOOKS}

    def test_every_book_has_a_unique_output_file(self):
        outputs = [spec.output for spec in build_dataset.SPECS.values()]
        assert len(set(outputs)) == len(outputs)


class TestPeriods:
    def test_every_catalog_book_has_a_period_the_app_knows(self):
        from app.books import PERIODS

        periods = {spec.period for spec in build_dataset.SPECS.values()}
        assert periods <= set(PERIODS)
        assert None not in periods
