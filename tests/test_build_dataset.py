"""Tests for scripts/build_dataset.py: the pure helpers, not the network fetches."""

import importlib.util
import sys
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

    def test_a_part_missing_from_the_text_is_an_error(self):
        with pytest.raises(ValueError, match="Introduction"):
            list(build_dataset.schema_units(SCHEMA, {"Orach Chayim": {"": []}}, [], []))

    def test_parts_in_a_text_that_is_not_keyed_by_part_is_an_error(self):
        with pytest.raises(ValueError):
            list(build_dataset.schema_units(SCHEMA, ["x"], [], []))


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
    CANDIDATES: ClassVar[list[tuple[str, str | None]]] = [
        ("Wikisource", "CC-BY-SA"),
        ("Torat Emet", "Public Domain"),
        ("Odd", "unknown"),
    ]
    PREFERENCE = ("Public Domain", "CC-BY-SA", "unknown")

    def test_prefers_the_earlier_license_whatever_the_listed_order(self):
        assert build_dataset.pick_version(self.CANDIDATES, self.PREFERENCE, None) == (
            "Torat Emet",
            "Public Domain",
        )

    def test_an_explicit_version_wins_over_the_preference(self):
        assert build_dataset.pick_version(self.CANDIDATES, self.PREFERENCE, "Wikisource") == (
            "Wikisource",
            "CC-BY-SA",
        )

    def test_a_license_outside_the_preference_is_not_allowed(self):
        with pytest.raises(ValueError, match="license"):
            build_dataset.pick_version([("Odd", "unknown")], ("Public Domain",), None)

    def test_an_explicit_version_must_exist_and_be_allowed(self):
        with pytest.raises(ValueError, match="Missing"):
            build_dataset.pick_version(self.CANDIDATES, self.PREFERENCE, "Missing")
        with pytest.raises(ValueError, match="license"):
            build_dataset.pick_version(self.CANDIDATES, ("Public Domain",), "Wikisource")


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


class TestOtherLicenses:
    def test_lists_the_licenses_that_differ_from_the_books_own(self):
        units = [{"license": "CC-BY-SA"}, {}, {"license": "unknown"}, {"license": "CC-BY-SA"}]
        assert build_dataset.other_licenses(units) == ["CC-BY-SA", "unknown"]

    def test_none_when_every_unit_has_the_books_license(self):
        assert build_dataset.other_licenses([{}, {}]) == []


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

    def test_the_books_own_license_is_one_it_allows(self):
        for spec in build_dataset.SPECS.values():
            assert spec.license in spec.license_preference

    def test_every_book_has_a_unique_output_file(self):
        outputs = [spec.output for spec in build_dataset.SPECS.values()]
        assert len(set(outputs)) == len(outputs)
