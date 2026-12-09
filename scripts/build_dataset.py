#!/usr/bin/env python3
"""Build the local datasets used by the app.

Downloads the Hebrew text of a work from Sefaria's public export bucket, cleans
the editorial HTML markup out of it, and writes one gzipped JSON file under
``data/``. A work with named parts (an introduction and a body, or the four
parts of the Tur) is split into one *unit* per leaf of its schema tree, each
with its own Sefaria title, so deep links stay exact.

This script is a *build-time* tool. Run it once (or whenever you want to
refresh a work); the resulting file is committed to the repository, and the
running application never touches the network.

    python scripts/build_dataset.py --book kitzur-shulchan-arukh

The script fetches one specific Sefaria version and stops, naming the work, if
that version's license is not on the work's allowed list: Sefaria's "merged"
text can blend in a second version with a different license.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import gzip
import html
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, cast

EXPORT = "https://storage.googleapis.com/sefaria-export"
SOURCE = "https://github.com/Sefaria/Sefaria-Export"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# Number of nested levels in a unit's text, and the citation scheme that cites it
# (see app/citation.py).
SCHEME_BY_DEPTH = {1: "section", 2: "chapter", 3: "chapter-segment"}

HTML_TAG = re.compile(r"<[^>]+>")
BR_TAG = re.compile(r"<br\s*/?>", re.IGNORECASE)
WHITESPACE = re.compile(r"\s+")
# Sefaria marks a footnote as a numbered marker followed by the note's own text; the
# note is not part of the work, so it must not be searchable.
FOOTNOTE = re.compile(
    r'<sup class="footnote-marker">.*?</sup>|<i class="footnote">.*?</i>', re.IGNORECASE | re.DOTALL
)


def clean_segment(text: str) -> str:
    """Strip Sefaria's display markup, footnotes included, from one segment of text."""
    text = FOOTNOTE.sub("", text)
    text = BR_TAG.sub(" ", text)
    text = HTML_TAG.sub("", text)
    # After the tags: an escaped "&lt;" must not be mistaken for the start of one.
    text = html.unescape(text)
    return WHITESPACE.sub(" ", text).strip()


@dataclass(frozen=True)
class BookSpec:
    """Which Sefaria texts a book is made of, and what is allowed into it.

    A book is either the explicit ``texts`` (by Sefaria title) or every text under
    ``category`` in the table of contents, minus ``skip_categories``. The books are
    listed in ``scripts/catalog.json``; see :func:`load_specs`.
    """

    id: str
    he: str
    en: str
    group: str  # one of app.books.GROUPS
    # Licenses a version may have, best first. A text with several versions gets the
    # one whose license comes earliest; a version with any other license is refused.
    license_preference: tuple[str, ...]
    # The book's own license; a unit under another carries its own. When ``None`` it is
    # the license most of the book's words are under.
    license: str | None = None
    # Credited as the text's source. When empty it is the title of the Sefaria version used.
    text_source: str = ""
    # Whether the book is also built for search (data/<id>.json.gz). Every book is built
    # for reading (data/read/<id>.zip).
    searchable: bool = False
    texts: tuple[str, ...] = ()
    category: tuple[str, ...] = ()
    skip_categories: tuple[str, ...] = ()
    # Exact Sefaria version titles for a text, best first, where no one version covers all
    # of it or the preference would pick wrongly. A unit comes from the first version
    # that has it.
    versions: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    # One group title (Hebrew, English) for every unit, instead of the text's own
    # title or the table-of-contents category that holds it.
    work: tuple[str, str] | None = None
    # The id of the book this one comments on, for a commentary read beside it.
    commentary_on: str | None = None
    # How this commentary's comments are marked in the text it is on: the commentator's name as
    # the markers spell it. Where the comments are numbered like the text's sections instead
    # (``(chapter, section, n)``), there is none.
    marker: str | None = None
    # Which unit of this commentary is on which unit of the other book, where the titles do not
    # say (the Mishnah Berurah is on the Shulchan Arukh's Orach Chayim).
    units_on: Mapping[str, str] = field(default_factory=dict)
    # The comments are numbered through each chapter, and the seif each is on is only said in
    # a ``[סעיף א']`` tag at the start of its first comment (the Kaf HaChayim).
    seif_tags: bool = False
    # When the work was written, as scripts/fetch_periods.py sets it (one of app.books.PERIODS).
    period: str | None = None
    # How central the work is to its field, where it is among the books to start with: 1 is first
    # (the library lists these ahead of the rest).
    core: int | None = None
    # Other names the book picker finds it by: its author, a nickname, the usual abbreviation, a
    # transliteration.
    aliases: tuple[str, ...] = ()
    # Who wrote it, as ``(Hebrew name, English name)``; none where the author is not known.
    author: tuple[str, str] | None = None
    # Schema leaves that no pinned version has text for, so a build with several versions may lack
    # them without failing (English titles, as the build prints them).
    missing_parts: tuple[str, ...] = ()
    # The text it is on has one section to a chapter (the Tur's siman), so all of a chapter's
    # comments go under it, in order.
    whole_chapter: bool = False

    @property
    def output(self) -> str:
        """File name under data/ of the search dataset."""
        return f"{self.id}.json.gz"


CATALOG_PATH = Path(__file__).resolve().parent / "catalog.json"


def spec_from_entry(entry: Mapping[str, Any]) -> BookSpec:
    """Make a :class:`BookSpec` from one entry of ``catalog.json``.

    Raises:
        ValueError: If the entry has a key the spec does not know, or lacks a required one.
    """
    known = {
        "id", "he", "en", "group", "textSource", "licensePreference", "license",
        "searchable", "texts", "category", "skipCategories", "versions", "work",
        "commentaryOn", "marker", "commentsOn", "seifTags", "wholeChapter", "missingParts",
        "period", "core", "aliases", "author",
    }  # fmt: skip
    unknown = set(entry) - known
    if unknown:
        raise ValueError(f"{entry.get('id')}: unknown catalog keys {sorted(unknown)}")
    try:
        return BookSpec(
            id=entry["id"],
            he=entry["he"],
            en=entry["en"],
            group=entry["group"],
            license_preference=tuple(entry["licensePreference"]),
            license=entry.get("license"),
            text_source=entry.get("textSource", ""),
            searchable=entry.get("searchable", False),
            texts=tuple(entry.get("texts", ())),
            category=tuple(entry.get("category", ())),
            skip_categories=tuple(entry.get("skipCategories", ())),
            versions={title: tuple(v) for title, v in entry.get("versions", {}).items()},
            work=(entry["work"][0], entry["work"][1]) if "work" in entry else None,
            commentary_on=entry.get("commentaryOn"),
            marker=entry.get("marker"),
            units_on=dict(entry.get("commentsOn", {})),
            seif_tags=entry.get("seifTags", False),
            period=entry.get("period"),
            core=entry.get("core"),
            aliases=tuple(entry.get("aliases", ())),
            author=(entry["author"]["he"], entry["author"]["en"]) if "author" in entry else None,
            missing_parts=tuple(entry.get("missingParts", ())),
            whole_chapter=entry.get("wholeChapter", False),
        )
    except KeyError as exc:
        raise ValueError(f"{entry.get('id')}: catalog entry lacks {exc}") from exc


def load_specs(path: Path = CATALOG_PATH) -> dict[str, BookSpec]:
    """Read ``catalog.json``: the books to build, in the order they are listed.

    Raises:
        ValueError: If an entry is malformed or two share an id.
    """
    specs: dict[str, BookSpec] = {}
    for entry in json.loads(path.read_text(encoding="utf-8")):
        spec = spec_from_entry(entry)
        if spec.id in specs:
            raise ValueError(f"{spec.id}: listed twice in the catalog")
        specs[spec.id] = spec
    return specs


SPECS = load_specs()


def fetch_json(url: str) -> Any:
    """GET ``url`` and parse the JSON, stopping the build with the address on failure."""
    try:
        with urllib.request.urlopen(url, timeout=180) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:  # pragma: no cover - network path
        raise SystemExit(f"HTTP {exc.code} for {url}") from exc


def find_leaf(contents: Sequence[dict[str, Any]], title: str) -> dict[str, Any]:
    """The table-of-contents entry for the text called ``title``.

    Raises:
        KeyError: If no text, or more than one, has that title.
    """
    found: list[dict[str, Any]] = []

    def visit(nodes: Sequence[dict[str, Any]]) -> None:
        for node in nodes:
            if "category" in node:
                visit(node.get("contents", []))
            elif node.get("title") == title:
                found.append(node)

    visit(contents)
    if len(found) != 1:
        raise KeyError(f"{len(found)} texts titled {title!r} in the table of contents")
    return found[0]


def version_file(version: str) -> str:
    """The export's file name for a version: Sefaria drops ``:`` and ``?`` from it."""
    return urllib.parse.quote(version.replace(":", "").replace("?", "") + ".json")


def text_depth(text: object) -> int:
    """How many list levels lie above the first string in ``text`` (0 if it has none)."""
    if isinstance(text, str):
        return 0
    if isinstance(text, list):
        return 1 + max((text_depth(child) for child in text), default=0)
    raise ValueError(f"unexpected {type(text).__name__} in nested text")


def walk_sections(text: object, arity: int) -> Iterator[tuple[tuple[int, ...], str]]:
    """Yield ``(ref, segment)`` for every non-empty leaf of nested text.

    Refs are 1-based indices, as Sefaria numbers chapters and sections.

    Raises:
        ValueError: If a leaf is not exactly ``arity`` levels deep.
    """

    def descend(node: object, ref: tuple[int, ...]) -> Iterator[tuple[tuple[int, ...], str]]:
        if isinstance(node, str):
            if len(ref) != arity:
                raise ValueError(f"text is {len(ref)} levels deep at {ref}, expected {arity}")
            if node.strip():
                yield ref, node
        elif isinstance(node, list):
            for index, child in enumerate(node, start=1):
                yield from descend(child, (*ref, index))
        else:
            raise ValueError(f"unexpected {type(node).__name__} in nested text at {ref}")

    yield from descend(text, ())


@dataclass(frozen=True)
class Unit:
    """One leaf of a work's schema tree: a text with its own title and numbering."""

    he: str
    en: str
    text: object
    # The title Sefaria's links use, where it is not ``en``: a part of a deep text is reached by
    # its numbers in the whole text (``Orot HaKodesh.3.2``).
    sefaria: str | None = None
    # The schema leaf this unit is, or is a part of when a deep text was split.
    leaf: str | None = None


_NUMERAL_LETTERS = (
    (400, "ת"), (300, "ש"), (200, "ר"), (100, "ק"), (90, "צ"), (80, "פ"), (70, "ע"), (60, "ס"),
    (50, "נ"), (40, "מ"), (30, "ל"), (20, "כ"), (10, "י"), (9, "ט"), (8, "ח"), (7, "ז"), (6, "ו"),
    (5, "ה"), (4, "ד"), (3, "ג"), (2, "ב"), (1, "א"),
)  # fmt: skip

# What a level that a deep text is split on is called in Hebrew, by its English name in Sefaria.
LEVEL_NAMES_HE = {"Volume": "כרך", "Gate": "שער", "Part": "חלק", "Book": "ספר"}


def hebrew_numeral(number: int) -> str:
    """A number in Hebrew letters, without geresh or gershayim: ``11`` is ``"יא"``."""
    if number in (15, 16):
        return "טו" if number == 15 else "טז"
    letters = []
    for value, letter in _NUMERAL_LETTERS:
        while number >= value:
            letters.append(letter)
            number -= value
    return "".join(letters)


def split_deep(unit: Unit, level_names: Sequence[str]) -> Iterator[Unit]:
    """A unit whose text is deeper than the citation schemes hold, as several units.

    The text is split on every level above its last two (the section and the paragraph), so a
    page stays a readable size; each part is a unit titled with its level and number.

    Args:
        unit: The unit, with its text.
        level_names: The English names of the text's levels, outermost first (Sefaria's
            ``sectionNames``).

    Yields:
        ``unit`` itself if its text fits, else one unit for each non-empty part.

    Raises:
        ValueError: If the text is deeper than the names given, or a level has no Hebrew name.
    """
    depth = text_depth(unit.text)
    if depth <= max(SCHEME_BY_DEPTH):
        yield unit
        return
    if len(level_names) < depth - 2:
        raise ValueError(
            f"{unit.en}: text is {depth} levels deep but has no section names for them"
        )
    yield from _split_levels(unit, level_names, depth - 2)


def _split_levels(unit: Unit, level_names: Sequence[str], levels: int) -> Iterator[Unit]:
    """``unit`` split on its first ``levels`` levels, each part titled with its level and number."""
    if levels == 0:
        yield unit
        return
    name = level_names[0]
    if name not in LEVEL_NAMES_HE:
        raise ValueError(f"{unit.en}: no Hebrew name for the level {name!r}")
    parts = cast(Sequence[object], unit.text)
    for index, child in enumerate(parts, start=1):
        if text_depth(child) == 0:
            continue
        part = Unit(
            f"{unit.he}, {LEVEL_NAMES_HE[name]} {hebrew_numeral(index)}",
            f"{unit.en}, {name} {index}",
            child,
            sefaria=f"{unit.sefaria or unit.en}.{index}",
        )
        yield from _split_levels(part, level_names[1:], levels - 1)


def schema_units(
    node: dict[str, Any],
    text: object,
    he: Sequence[str],
    en: Sequence[str],
    lenient: bool = False,
) -> Iterator[Unit]:
    """The leaves of a Sefaria schema tree, each with its titles and its text.

    A node's titles are appended to its parents'; the unnamed default node
    (empty titles) adds nothing, so a work's body is titled as the work itself.

    Args:
        node: A node of the schema tree.
        text: The text under that node.
        he: The Hebrew titles of the node's ancestors.
        en: Their English titles.
        lenient: Skip a part the text lacks instead of refusing. For a work whose versions
            each hold some of its parts (one volume to a version).

    Raises:
        ValueError: If the text lacks a child the schema lists, unless ``lenient``.
    """
    he = [*he, node["heTitle"]] if node.get("heTitle") else list(he)
    en = [*en, node["enTitle"]] if node.get("enTitle") else list(en)
    children = node.get("nodes")
    if not children:
        leaf = Unit(", ".join(he), ", ".join(en), text, leaf=", ".join(en))
        for part in split_deep(leaf, node.get("sectionNames", [])):
            yield replace(part, leaf=leaf.leaf)
        return
    if not isinstance(text, dict):
        raise ValueError(f"{', '.join(en)}: schema has parts but the text is not keyed by part")
    for child in children:
        key = child.get("enTitle", "")
        if key not in text:
            if lenient:
                continue
            raise ValueError(f"{', '.join(en)}: text has no part {key!r}")
        yield from schema_units(child, text[key], he, en, lenient)


def schema_leaf_titles(node: dict[str, Any], en: Sequence[str] = ()) -> Iterator[str]:
    """The English titles of a schema tree's leaves, as :func:`schema_units` titles them."""
    en = [*en, node["enTitle"]] if node.get("enTitle") else list(en)
    children = node.get("nodes")
    if not children:
        yield ", ".join(en)
        return
    for child in children:
        yield from schema_leaf_titles(child, en)


def missing_parts(schema: dict[str, Any], built: Sequence[str]) -> list[str]:
    """The schema's leaves that no built unit came from.

    Args:
        schema: A work's schema tree.
        built: The leaf each built unit came from (``Unit.leaf``).
    """
    return [leaf for leaf in schema_leaf_titles(schema) if leaf not in built]


def build_unit(
    unit: Unit, group_he: str, group_en: str, markers: Mapping[str, str] | None = None
) -> dict[str, Any] | None:
    """Shape one unit as a dataset entry, or ``None`` if it has no text.

    Raises:
        ValueError: If the unit's numbering is deeper than the citation schemes allow,
            or is not uniform.
    """
    depth = text_depth(unit.text)
    if depth == 0:
        return None
    if depth not in SCHEME_BY_DEPTH:
        raise ValueError(f"{unit.en}: text is {depth} levels deep, schemes cover 1 to 3")
    sections = []
    for ref, raw in walk_sections(unit.text, depth):
        segment = clean_segment(raw)
        if not segment:
            continue
        section: dict[str, Any] = {"ref": list(ref), "segments": [segment]}
        notes = extract_notes(raw, markers) if markers else {}
        if notes:
            section["notes"] = notes
        sections.append(section)
    if not sections:
        return None
    return {
        "he": unit.he,
        "en": unit.en,
        "sefariaTitle": unit.sefaria or unit.en,
        "work": group_en,
        "workHe": group_he,
        "citationScheme": SCHEME_BY_DEPTH[depth],
        "sections": sections,
    }


# A version must have at least this share of the words of the fullest allowed version to be
# preferred for its license: Sefaria often has a fragment (one chapter, a lone edition's
# preface) under a friendlier license than the whole text.
MIN_SHARE_OF_FULLEST = 0.5


def raw_word_count(text: object) -> int:
    """Words in a Sefaria text of any nesting (lists, dicts, strings), markup included."""
    if isinstance(text, str):
        return len(text.split())
    if isinstance(text, list):
        return sum(raw_word_count(child) for child in text)
    if isinstance(text, dict):
        return sum(raw_word_count(child) for child in text.values())
    return 0


def pick_version(
    candidates: Sequence[tuple[str, str | None, int]],
    preference: Sequence[str],
    explicit: str | None,
) -> tuple[str, str]:
    """Choose which of a text's versions to build from.

    Args:
        candidates: ``(version title, license, word count)`` for every Hebrew version, in
            the export's order.
        preference: Allowed licenses, best first.
        explicit: A version title that must be used, if the spec names one.

    Returns:
        The chosen ``(version title, license)``: of the allowed versions with at least
        ``MIN_SHARE_OF_FULLEST`` of the fullest one's words, the one whose license comes
        earliest in ``preference``.

    Raises:
        ValueError: If the explicit version is missing, or the chosen version (or every
            version) has a license outside ``preference``.
    """
    if explicit is not None:
        match = next((c for c in candidates if c[0] == explicit), None)
        if match is None:
            raise ValueError(f"version {explicit!r} not among {[c[0] for c in candidates]}")
        candidates = [match]
    allowed = [(v, lic, words) for v, lic, words in candidates if lic and lic in preference]
    if not allowed:
        raise ValueError(
            f"no version has an allowed license {list(preference)}: "
            f"{[(c[0], c[1]) for c in candidates]}"
        )
    fullest = max(words for _, _, words in allowed)
    complete = [c for c in allowed if c[2] >= MIN_SHARE_OF_FULLEST * fullest]
    version, license_name, _ = min(complete, key=lambda c: preference.index(c[1]))
    return version, license_name


def category_leaves(
    contents: Sequence[dict[str, Any]], path: Sequence[str], skip: Sequence[str]
) -> list[tuple[dict[str, Any], str | None, str | None]]:
    """The texts under a category path, each with the category that directly holds it.

    Returns:
        ``(leaf, Hebrew category, English category)`` in table-of-contents order; the
        category names are ``None`` for a text directly under ``path``.

    Raises:
        KeyError: If ``path`` is not in the table of contents.
    """
    for name in path:
        match = next((c for c in contents if c.get("category") == name), None)
        if match is None:
            raise KeyError(f"category {name!r} is not in the table of contents")
        contents = match.get("contents", [])

    def collect(
        nodes: Sequence[dict[str, Any]], he: str | None, en: str | None
    ) -> list[tuple[dict[str, Any], str | None, str | None]]:
        found: list[tuple[dict[str, Any], str | None, str | None]] = []
        for node in nodes:
            if "category" not in node:
                found.append((node, he, en))
            elif node["category"] not in skip:
                found.extend(
                    collect(node.get("contents", []), node.get("heCategory"), node["category"])
                )
        return found

    return collect(contents, None, None)


def main_license(units: Sequence[dict[str, Any]]) -> str:
    """The license most of the units' words are under."""
    words: dict[str, int] = {}
    for unit in units:
        words[unit["license"]] = words.get(unit["license"], 0) + count_words([unit])
    return max(words, key=lambda name: words[name])


_LETTER_VALUES: dict[str, int] = {
    **dict(zip("אבגדהוזחט", range(1, 10), strict=True)),
    **dict(zip("יכלמנסעפצ", range(10, 100, 10), strict=True)),
    **{"ק": 100, "ר": 200, "ש": 300, "ת": 400},
    **{"ך": 20, "ם": 40, "ן": 50, "ף": 80, "ץ": 90},  # the final forms count as their plain ones
}
# <i data-commentator="Mishnah Berurah" data-label="א"></i>, or with a number instead of a label
# (<i data-commentator="Turei Zahav" data-order="3"></i>). A few texts write the name without the
# opening quote.
MARKER = re.compile(r'<i data-commentator="?([^"=]+?)"? data-[^>]*></i>')
LABEL = re.compile(r'data-label="([^"]+)"')
ORDER = re.compile(r'data-order="(\d+)"')


def hebrew_label(label: str) -> int:
    """The number a Hebrew-numeral label stands for: ``"יב"`` is 12, other characters count 0."""
    return sum(_LETTER_VALUES.get(letter, 0) for letter in label)


_SEIF_TAG = re.compile(r"\[סעיף ([א-ת\"״]+)['׳]?\]\s*")
_COMMENT_NUMBER = re.compile(r"^[א-ת\"״]+\)\s*")


def place_by_seif_tag(unit: dict[str, Any]) -> None:
    """Renumber a commentary's comments ``(chapter, seif, n)`` from its ``[סעיף א']`` tags.

    The comments run ``(chapter, n, 1)``; a tag at the start of a comment says the seif that
    it and the untagged comments after it are on. Each comment keeps its own number as ``n``,
    and loses the number and tag that the placement now says.

    Raises:
        ValueError: If a comment has no tag before it in its chapter.
    """
    chapter = seif = 0
    for section in unit["sections"]:
        text = _COMMENT_NUMBER.sub("", section["segments"][0], count=1)
        found = _SEIF_TAG.match(text)
        if found:
            seif = hebrew_label(found.group(1).replace('"', "").replace("״", ""))
            text = text[found.end() :]
        elif section["ref"][0] != chapter:
            raise ValueError(f"{unit['en']}: comment {section['ref']} is before any seif tag")
        chapter = section["ref"][0]
        section["ref"] = [chapter, seif, section["ref"][1]]
        section["segments"] = [text]


def place_whole_chapter(unit: dict[str, Any]) -> None:
    """Renumber a commentary's comments ``(chapter, 1, n)``, ``n`` counting through the chapter."""
    chapter = count = 0
    for section in unit["sections"]:
        if section["ref"][0] != chapter:
            chapter, count = section["ref"][0], 0
        count += 1
        section["ref"] = [chapter, 1, count]


def extract_notes(raw: str, markers: Mapping[str, str]) -> dict[str, list[int]]:
    """The numbers of the comments that a segment's markers point to, by commentary book.

    Sefaria marks, in the text, the word each note of a commentary hangs on, numbering the
    notes the way the commentary does. Those markers are what places a comment under the
    section it is on, where the commentary is not numbered like the text.

    Args:
        raw: A segment as Sefaria has it, markers included.
        markers: Commentator name as the markers spell it -> id of the commentary book.

    Returns:
        ``{book id: [comment numbers, in the order of the markers]}``, only for books asked for.
    """
    notes: dict[str, list[int]] = {}
    for found in MARKER.finditer(raw):
        book = markers.get(found.group(1))
        if not book:
            continue
        label, order = LABEL.search(found.group(0)), ORDER.search(found.group(0))
        number = hebrew_label(label.group(1)) if label else int(order.group(1)) if order else None
        if number is not None:
            notes.setdefault(book, []).append(number)
    return notes


def source_of(units: Sequence[dict[str, Any]]) -> str:
    """The versions a book was made from, each once, in the order they were first used."""
    return ", ".join(dict.fromkeys(unit["version"].strip() for unit in units))


def comments_on(title: str) -> str | None:
    """The unit a commentary unit is on, from its title.

    ``"Kessef Mishneh on Mishneh Torah, Sabbath"`` is on ``"Mishneh Torah, Sabbath"``.

    Returns:
        The part of the title after its first `` on ``, or ``None`` if there is none.
    """
    found = re.match(r".+? on (.+)$", title)
    return found.group(1) if found else None


def other_licenses(units: Sequence[dict[str, Any]]) -> list[str]:
    """The licenses units, or single pages of them, carry of their own.

    A unit or page under the book's license carries none.
    """
    found = {unit["license"] for unit in units if "license" in unit}
    for unit in units:
        found.update(unit.get("pageLicenses", {}).values())
    return sorted(found)


def fill_missing_pages(base: dict[str, Any], extra: dict[str, Any], version: str) -> None:
    """Add to ``base`` the pages that ``extra`` (the same unit, another version) has and it lacks.

    Sefaria often has one text in several versions that each cover part of it. The pages
    added keep the license of the version they came from in ``base["pageLicenses"]``
    (unless it is the unit's own), and the version is listed in ``base["alsoFrom"]``. A
    page ``base`` already has is left as it is. Only units cited by chapter are filled; a
    unit cited by one running number has no pages to tell apart.

    Args:
        base: A dataset unit, changed in place.
        extra: The same unit as another version made it.
        version: That version's title.
    """
    if base["citationScheme"] == "section" or extra["citationScheme"] != base["citationScheme"]:
        return
    have = {section["ref"][0] for section in base["sections"]}
    added = [section for section in extra["sections"] if section["ref"][0] not in have]
    if not added:
        return
    base["sections"] = sorted(base["sections"] + added, key=lambda section: section["ref"])
    base.setdefault("alsoFrom", []).append(version)
    if extra["license"] != base["license"]:
        licenses = base.setdefault("pageLicenses", {})
        licenses.update({str(section["ref"][0]): extra["license"] for section in added})


def count_words(units: Sequence[dict[str, Any]]) -> int:
    """Words in the segments of every unit."""
    return sum(
        len(seg.split()) for unit in units for sec in unit["sections"] for seg in sec["segments"]
    )


def build_text(
    spec: BookSpec,
    leaf: dict[str, Any],
    group: tuple[str, str] | None,
    markers: Mapping[str, str],
) -> list[dict[str, Any]]:
    """Download one text, choose and check its version, and shape its units.

    Args:
        spec: The book being built.
        leaf: The text's table-of-contents entry.
        group: ``(Hebrew, English)`` title for the units' ``work``; the text's own
            title when ``None``.
        markers: The commentators whose markers to keep, as in :func:`extract_notes`.
    """
    title = leaf["title"]
    base = f"{EXPORT}/json/" + urllib.parse.quote("/".join([*leaf["categories"], title]))
    merged = fetch_json(f"{base}/Hebrew/merged.json")
    versions = [entry[0] for entry in merged["versions"]]
    fetched: dict[str, dict[str, Any]] = {}

    def candidate(version: str) -> tuple[str, str | None, int]:
        fetched[version] = fetch_json(f"{base}/Hebrew/{version_file(version)}")
        data = fetched[version]
        return version, data.get("license"), raw_word_count(data.get("text"))

    wanted = spec.versions.get(title) or ()
    candidates = [candidate(v) for v in (wanted or versions)]
    try:
        chosen = (
            [pick_version(candidates, spec.license_preference, v) for v in wanted]
            if wanted
            else [pick_version(candidates, spec.license_preference, None)]
        )
    except ValueError as exc:
        raise SystemExit(f"{title}: {exc}") from exc

    # A text with no parts has no schema: it is one unit titled as the work.
    group_he, group_en = group or (merged["heTitle"], merged["title"])
    units: dict[str, dict[str, Any]] = {}
    seen: list[str] = []
    for version, license_name in chosen:
        data = fetched[version]
        schema = (
            data.get("schema")
            or merged.get("schema")
            or {
                "heTitle": merged["heTitle"],
                "enTitle": merged["title"],
                "sectionNames": merged.get("sectionNames", []),
            }
        )
        for unit in schema_units(schema, data["text"], [], [], lenient=len(chosen) > 1):
            seen.append(unit.leaf or unit.en)
            entry = build_unit(unit, group_he, group_en, markers)
            if entry is None:
                continue
            entry["version"] = version
            entry["license"] = license_name
            if entry["he"] in units:  # another version of a unit already built: its other pages
                fill_missing_pages(units[entry["he"]], entry, version)
            else:
                units[entry["he"]] = entry
    if (
        len(chosen) > 1
    ):  # parts were skipped where a version lacks them: some version must have each
        absent = [part for part in missing_parts(schema, seen) if part not in spec.missing_parts]
        if absent:
            raise SystemExit(f"{title}: no chosen version has the parts {absent}")
    return list(units.values())


def book_targets(
    spec: BookSpec, toc: Sequence[dict[str, Any]]
) -> list[tuple[dict[str, Any], tuple[str, str] | None]]:
    """The texts a book is made of, each with the ``(Hebrew, English)`` title its units go under.

    Args:
        spec: The book.
        toc: Sefaria's table of contents.
    """
    if spec.category:
        return [
            (leaf, (he, en) if he and en and not spec.work else spec.work)
            for leaf, he, en in category_leaves(toc, spec.category, spec.skip_categories)
        ]
    return [(find_leaf(toc, title), spec.work) for title in spec.texts]


def build_book(spec: BookSpec) -> dict[str, Any]:
    """Download a book's texts, check their licenses, and shape them as a dataset."""
    print(f"Fetching {spec.id}…", file=sys.stderr)
    targets = book_targets(spec, fetch_json(f"{EXPORT}/table_of_contents.json"))

    # The commentaries on this book whose comments are marked in its text.
    markers = {
        other.marker: other.id
        for other in SPECS.values()
        if other.commentary_on == spec.id and other.marker
    }
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        per_text = list(
            pool.map(lambda target: build_text(spec, target[0], target[1], markers), targets)
        )
    units = [unit for text_units in per_text for unit in text_units]
    if not units:
        raise SystemExit(f"{spec.id}: no text found")
    names = [unit["he"] for unit in units]
    if len(set(names)) != len(names):
        raise SystemExit(f"{spec.id}: unit names are not unique")
    for unit in units:
        print(f"  {unit['en']:<48} {len(unit['sections']):>5} sections", file=sys.stderr)

    if spec.seif_tags:
        for unit in units:
            place_by_seif_tag(unit)
    if spec.whole_chapter:
        for unit in units:
            place_whole_chapter(unit)
    if spec.commentary_on:
        for unit in units:
            unit["commentsOn"] = spec.units_on.get(unit["en"]) or comments_on(unit["en"])
    license_name = spec.license or main_license(units)
    for unit in units:
        if unit["license"] == license_name:
            del unit["license"]
    return {
        "book": spec.id,
        # The book's default is how its largest unit is cited: a short introduction
        # that happens to come first must not decide it.
        "citationScheme": max(units, key=lambda unit: len(unit["sections"]))["citationScheme"],
        "source": SOURCE,
        "textSource": spec.text_source or source_of(units),
        "license": license_name,
        "otherLicenses": other_licenses(units),
        "unitCount": len(units),
        "wordCount": count_words(units),
        "units": units,
    }


def write_dataset(path: Path, dataset: dict[str, Any]) -> None:
    """Write ``dataset`` gzipped.

    The header fields must stay ahead of ``units``: ``app.books.read_header``
    reads them without parsing the whole file.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    # The notes only place comments in the reader; search has no use for them.
    searchable = {
        **dataset,
        "units": [
            {
                **unit,
                "sections": [
                    {key: value for key, value in section.items() if key != "notes"}
                    for section in unit["sections"]
                ],
            }
            for unit in dataset["units"]
        ],
    }
    payload = json.dumps(searchable, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with gzip.open(path, "wb", compresslevel=9) as handle:
        handle.write(payload)
    size_mb = path.stat().st_size / 1024 / 1024
    print(
        f"\nWrote {path}: {dataset['unitCount']} units, "
        f"{dataset['wordCount']:,} words, {size_mb:.2f} MB gzipped",
        file=sys.stderr,
    )


# --- The reading archive: one zip per book, one member per page --------------------

ARCHIVE_FORMAT = 1
# A unit numbered by one running number (an introduction) is read this many sections
# at a time; a unit numbered by chapter is read a chapter at a time.
SECTIONS_PER_BLOCK = 50


def split_pages(unit: Mapping[str, Any]) -> dict[int, list[list[Any]]]:
    """Split a unit's sections into the pages it is read in.

    Args:
        unit: A dataset unit.

    Returns:
        ``{page number: [[ref, text], ...]}`` in reading order. A page is a chapter (the
        first part of a ref) for a unit cited by chapter, and a block of
        ``SECTIONS_PER_BLOCK`` sections for a unit cited by one running number.
    """
    pages: dict[int, list[list[Any]]] = {}
    by_block = unit["citationScheme"] == "section"
    for section in unit["sections"]:
        ref = section["ref"]
        page = (ref[0] - 1) // SECTIONS_PER_BLOCK + 1 if by_block else ref[0]
        row = [ref, " ".join(section["segments"])]
        if "notes" in section:
            row.append(section["notes"])
        pages.setdefault(page, []).append(row)
    return pages


def write_read_archive(path: Path, dataset: Mapping[str, Any], spec: BookSpec, order: int) -> None:
    """Write a book as a zip of ``header.json`` and one JSON member per page.

    The members are ``<unit index>/<page>.json``, each ``{"sections": [[ref, text], ...]}``,
    so reading a page decompresses only that page. ``app/read_store.py`` reads this.

    Args:
        path: The zip to write.
        dataset: A book as built by :func:`build_book`.
        spec: The book's catalog entry, for its names and group.
        order: The book's position in the catalog, kept in the header for listing.
    """
    members: list[tuple[str, str]] = []
    header_units = []
    for index, unit in enumerate(dataset["units"]):
        pages = split_pages(unit)
        header_units.append(
            {
                "he": unit["he"],
                "en": unit["en"],
                "workHe": unit["workHe"],
                "workEn": unit["work"],
                "commentsOn": unit.get("commentsOn"),
                "sefariaTitle": unit["sefariaTitle"],
                "citationScheme": unit["citationScheme"],
                "version": unit.get("version"),
                **({"license": unit["license"]} if "license" in unit else {}),
                **({"pageLicenses": unit["pageLicenses"]} if "pageLicenses" in unit else {}),
                "pageKind": "block" if unit["citationScheme"] == "section" else "chapter",
                "pages": sorted(pages),
            }
        )
        members.extend(
            (
                f"{index}/{number}.json",
                json.dumps({"sections": sections}, ensure_ascii=False, separators=(",", ":")),
            )
            for number, sections in pages.items()
        )
    header = {
        "format": ARCHIVE_FORMAT,
        "id": spec.id,
        "he": spec.he,
        "en": spec.en,
        "group": spec.group,
        "commentaryOn": spec.commentary_on,
        "order": order,
        "source": dataset["source"],
        "textSource": dataset["textSource"],
        "license": dataset["license"],
        "otherLicenses": dataset["otherLicenses"],
        "wordCount": dataset["wordCount"],
        "units": header_units,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        archive.writestr(
            "header.json", json.dumps(header, ensure_ascii=False, separators=(",", ":"))
        )
        for name, body in members:
            archive.writestr(name, body)
    print(
        f"Wrote {path}: {len(members)} pages, {path.stat().st_size / 1024 / 1024:.2f} MB zipped",
        file=sys.stderr,
    )


def read_dataset(path: Path) -> dict[str, Any]:
    """Load a search dataset written by :func:`write_dataset`."""
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        data: dict[str, Any] = json.load(handle)
    return data


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build books' datasets under data/.")
    parser.add_argument(
        "--book",
        nargs="+",
        required=True,
        metavar="ID",
        help=f"book ids from the catalog, or 'all' ({len(SPECS)} books)",
    )
    parser.add_argument(
        "--archive-from-dataset",
        action="store_true",
        help="write only the reading archive, from the committed search dataset (no network)",
    )
    args = parser.parse_args(argv)
    ids = list(SPECS) if args.book == ["all"] else args.book
    unknown = [book for book in ids if book not in SPECS]
    if unknown:
        parser.error(f"not in the catalog: {unknown}")
    order = {book_id: index for index, book_id in enumerate(SPECS)}
    for book_id in ids:
        spec = SPECS[book_id]
        if args.archive_from_dataset:
            dataset = read_dataset(DATA_DIR / spec.output)
        else:
            dataset = build_book(spec)
            if spec.searchable:
                write_dataset(DATA_DIR / spec.output, dataset)
        write_read_archive(DATA_DIR / "read" / f"{spec.id}.zip", dataset, spec, order[book_id])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
