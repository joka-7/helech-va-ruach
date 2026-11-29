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
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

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
    ``category`` in the table of contents, minus ``skip_categories``.
    """

    id: str
    output: str  # file name under data/
    text_source: str
    license: str  # the book's own license; a unit under another carries its own
    # Licenses a version may have, best first. A text with several versions gets the
    # one whose license comes earliest; a version with any other license is refused.
    license_preference: tuple[str, ...]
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


PUBLIC_DOMAIN_FIRST = ("Public Domain", "CC0", "CC-BY", "CC-BY-SA", "CC-BY-NC", "unknown")

SPECS: dict[str, BookSpec] = {
    spec.id: spec
    for spec in (
        BookSpec(
            id="kitzur-shulchan-arukh",
            output="kitzur-shulchan-arukh.json.gz",
            text_source="Torat Emet",
            license="Public Domain",
            license_preference=("Public Domain",),
            texts=("Kitzur Shulchan Arukh",),
        ),
        BookSpec(
            id="mesillat-yesharim",
            output="mesillat-yesharim.json.gz",
            text_source="Sefaria's Hebrew edition",
            license="Public Domain",
            license_preference=("Public Domain",),
            texts=("Mesillat Yesharim",),
        ),
        BookSpec(
            id="kuzari",
            output="kuzari.json.gz",
            text_source="Sefaria's Hebrew edition",
            license="CC-BY-SA",
            license_preference=("CC-BY-SA",),
            texts=("Kuzari",),
        ),
        BookSpec(
            id="mishneh-torah",
            output="mishneh-torah.json.gz",
            text_source="Torat Emet and Wikisource",
            license="Public Domain",
            license_preference=("Public Domain", "CC-BY-SA", "unknown"),
            category=("Halakhah", "Mishneh Torah"),
            skip_categories=("Commentary",),
        ),
        BookSpec(
            id="tur",
            output="tur.json.gz",
            text_source="Vilna 1923 and Warsaw 1861",
            license="Public Domain",
            license_preference=("Public Domain",),
            texts=("Tur",),
            versions={
                "Tur": (
                    "Orach Chaim, Vilna, 1923",
                    "Yoreh Deah, Vilna, 1923",
                    "Even HaEzer, Vilna, 1923",
                    "Choshen Mishpat, Vilna, 1923",
                    "Warsaw 1861",
                )
            },
        ),
        BookSpec(
            id="shulchan-arukh",
            output="shulchan-arukh.json.gz",
            text_source="Lemberg editions and Torat Emet",
            license="Public Domain",
            license_preference=("Public Domain", "unknown"),
            texts=(
                "Shulchan Arukh, Introduction",
                "Shulchan Arukh, Orach Chayim",
                "Shulchan Arukh, Yoreh De'ah",
                "Shulchan Arukh, Even HaEzer",
                "Shulchan Arukh, Choshen Mishpat",
            ),
            work=("שולחן ערוך", "Shulchan Arukh"),
        ),
        BookSpec(
            id="arukh-hashulchan",
            output="arukh-hashulchan.json.gz",
            text_source="Vilna 1923-29 and Wikisource",
            license="Public Domain",
            license_preference=("Public Domain", "CC-BY-SA"),
            texts=("Arukh HaShulchan",),
            versions={
                "Arukh HaShulchan": (
                    "Aruch HaShulchan, Vilna 1923-29",
                    "Aruch HaShulchan, Choshen Mishpat. Vilna 1923-29",
                    "Arukh HaShulchan, Orach Chayim -- Wikisource",
                )
            },
        ),
    )
}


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


def schema_units(
    node: dict[str, Any], text: object, he: Sequence[str], en: Sequence[str]
) -> Iterator[Unit]:
    """The leaves of a Sefaria schema tree, each with its titles and its text.

    A node's titles are appended to its parents'; the unnamed default node
    (empty titles) adds nothing, so a work's body is titled as the work itself.

    Raises:
        ValueError: If the text lacks a child the schema lists.
    """
    he = [*he, node["heTitle"]] if node.get("heTitle") else list(he)
    en = [*en, node["enTitle"]] if node.get("enTitle") else list(en)
    children = node.get("nodes")
    if not children:
        yield Unit(", ".join(he), ", ".join(en), text)
        return
    if not isinstance(text, dict):
        raise ValueError(f"{', '.join(en)}: schema has parts but the text is not keyed by part")
    for child in children:
        key = child.get("enTitle", "")
        if key not in text:
            raise ValueError(f"{', '.join(en)}: text has no part {key!r}")
        yield from schema_units(child, text[key], he, en)


def build_unit(unit: Unit, group_he: str, group_en: str) -> dict[str, Any] | None:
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
    sections = [
        {"ref": list(ref), "segments": [segment]}
        for ref, raw in walk_sections(unit.text, depth)
        if (segment := clean_segment(raw))
    ]
    if not sections:
        return None
    return {
        "he": unit.he,
        "en": unit.en,
        "sefariaTitle": unit.en,
        "work": group_en,
        "workHe": group_he,
        "citationScheme": SCHEME_BY_DEPTH[depth],
        "sections": sections,
    }


def pick_version(
    candidates: Sequence[tuple[str, str | None]],
    preference: Sequence[str],
    explicit: str | None,
) -> tuple[str, str]:
    """Choose which of a text's versions to build from.

    Args:
        candidates: ``(version title, license)`` for every Hebrew version, in the
            export's order.
        preference: Allowed licenses, best first.
        explicit: A version title that must be used, if the spec names one.

    Returns:
        The chosen ``(version title, license)``.

    Raises:
        ValueError: If the explicit version is missing, or the chosen version (or every
            version) has a license outside ``preference``.
    """
    if explicit is not None:
        match = next((c for c in candidates if c[0] == explicit), None)
        if match is None:
            raise ValueError(f"version {explicit!r} not among {[c[0] for c in candidates]}")
        candidates = [match]
    allowed = [(v, lic) for v, lic in candidates if lic is not None and lic in preference]
    if not allowed:
        raise ValueError(
            f"no version has an allowed license {list(preference)}: "
            f"{[(c[0], c[1]) for c in candidates]}"
        )
    return min(allowed, key=lambda c: preference.index(c[1]))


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


def other_licenses(units: Sequence[dict[str, Any]]) -> list[str]:
    """The licenses units carry of their own (a unit under the book's license carries none)."""
    return sorted({unit["license"] for unit in units if "license" in unit})


def count_words(units: Sequence[dict[str, Any]]) -> int:
    """Words in the segments of every unit."""
    return sum(
        len(seg.split()) for unit in units for sec in unit["sections"] for seg in sec["segments"]
    )


def build_text(
    spec: BookSpec,
    leaf: dict[str, Any],
    group: tuple[str, str] | None,
) -> list[dict[str, Any]]:
    """Download one text, choose and check its version, and shape its units.

    Args:
        spec: The book being built.
        leaf: The text's table-of-contents entry.
        group: ``(Hebrew, English)`` title for the units' ``work``; the text's own
            title when ``None``.
    """
    title = leaf["title"]
    base = f"{EXPORT}/json/" + urllib.parse.quote("/".join([*leaf["categories"], title]))
    merged = fetch_json(f"{base}/Hebrew/merged.json")
    versions = [entry[0] for entry in merged["versions"]]
    fetched: dict[str, dict[str, Any]] = {}

    def candidate(version: str) -> tuple[str, str | None]:
        fetched[version] = fetch_json(f"{base}/Hebrew/{version_file(version)}")
        return version, fetched[version].get("license")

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
    units: list[dict[str, Any]] = []
    seen: set[str] = set()
    for version, license_name in chosen:
        data = fetched[version]
        schema = (
            data.get("schema")
            or merged.get("schema")
            or {"heTitle": merged["heTitle"], "enTitle": merged["title"]}
        )
        for unit in schema_units(schema, data["text"], [], []):
            entry = build_unit(unit, group_he, group_en)
            if entry is None or entry["he"] in seen:
                continue
            seen.add(entry["he"])
            entry["version"] = version
            if license_name != spec.license:
                entry["license"] = license_name
            units.append(entry)
    return units


def build_book(spec: BookSpec) -> dict[str, Any]:
    """Download a book's texts, check their licenses, and shape them as a dataset."""
    print(f"Fetching {spec.id}…", file=sys.stderr)
    toc = fetch_json(f"{EXPORT}/table_of_contents.json")
    if spec.category:
        targets = [
            (leaf, (he, en) if he and en and not spec.work else spec.work)
            for leaf, he, en in category_leaves(toc, spec.category, spec.skip_categories)
        ]
    else:
        targets = [(find_leaf(toc, title), spec.work) for title in spec.texts]

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        per_text = list(pool.map(lambda target: build_text(spec, *target), targets))
    units = [unit for text_units in per_text for unit in text_units]
    if not units:
        raise SystemExit(f"{spec.id}: no text found")
    names = [unit["he"] for unit in units]
    if len(set(names)) != len(names):
        raise SystemExit(f"{spec.id}: unit names are not unique")
    for unit in units:
        print(f"  {unit['en']:<48} {len(unit['sections']):>5} sections", file=sys.stderr)

    return {
        "book": spec.id,
        # The book's default is how its largest unit is cited: a short introduction
        # that happens to come first must not decide it.
        "citationScheme": max(units, key=lambda unit: len(unit["sections"]))["citationScheme"],
        "source": SOURCE,
        "textSource": spec.text_source,
        "license": spec.license,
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
    payload = json.dumps(dataset, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with gzip.open(path, "wb", compresslevel=9) as handle:
        handle.write(payload)
    size_mb = path.stat().st_size / 1024 / 1024
    print(
        f"\nWrote {path}: {dataset['unitCount']} units, "
        f"{dataset['wordCount']:,} words, {size_mb:.2f} MB gzipped",
        file=sys.stderr,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build a book's dataset under data/.")
    parser.add_argument("--book", choices=sorted(SPECS), required=True)
    args = parser.parse_args(argv)
    spec = SPECS[args.book]
    write_dataset(DATA_DIR / spec.output, build_book(spec))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
