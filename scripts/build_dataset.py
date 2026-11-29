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
import gzip
import html
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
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
    """Which Sefaria text a book is, and what is allowed into it."""

    id: str
    output: str  # file name under data/
    title: str  # Sefaria's title of the text
    version: str | None  # exact Sefaria version title; None = the text's only version
    allowed_licenses: frozenset[str]
    text_source: str


SPECS: dict[str, BookSpec] = {
    spec.id: spec
    for spec in (
        BookSpec(
            id="kitzur-shulchan-arukh",
            output="kitzur-shulchan-arukh.json.gz",
            title="Kitzur Shulchan Arukh",
            version=None,
            allowed_licenses=frozenset({"Public Domain"}),
            text_source="Torat Emet",
        ),
        BookSpec(
            id="mesillat-yesharim",
            output="mesillat-yesharim.json.gz",
            title="Mesillat Yesharim",
            version=None,
            allowed_licenses=frozenset({"Public Domain"}),
            text_source="Sefaria's Hebrew edition",
        ),
        BookSpec(
            id="kuzari",
            output="kuzari.json.gz",
            title="Kuzari",
            version=None,
            allowed_licenses=frozenset({"CC-BY-SA"}),
            text_source="Sefaria's Hebrew edition",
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
        "seder": group_en,
        "sederHe": group_he,
        "citationScheme": SCHEME_BY_DEPTH[depth],
        "sections": sections,
    }


def count_words(units: Sequence[dict[str, Any]]) -> int:
    """Words in the segments of every unit."""
    return sum(
        len(seg.split()) for unit in units for sec in unit["sections"] for seg in sec["segments"]
    )


def build_book(spec: BookSpec) -> dict[str, Any]:
    """Download one work, check its license, and shape it as a dataset."""
    print(f"Fetching {spec.title}…", file=sys.stderr)
    toc = fetch_json(f"{EXPORT}/table_of_contents.json")
    leaf = find_leaf(toc, spec.title)
    base = f"{EXPORT}/json/" + urllib.parse.quote("/".join([*leaf["categories"], spec.title]))
    merged = fetch_json(f"{base}/Hebrew/merged.json")
    versions = [entry[0] for entry in merged["versions"]]
    version = spec.version or (versions[0] if len(versions) == 1 else None)
    if version is None or version not in versions:
        raise SystemExit(f"{spec.title}: version {spec.version!r} not among {versions}")

    data = fetch_json(f"{base}/Hebrew/{version_file(version)}")
    if data.get("license") not in spec.allowed_licenses:
        raise SystemExit(
            f"{spec.title}: version {version!r} is licensed {data.get('license')!r}, "
            f"not one of {sorted(spec.allowed_licenses)}"
        )

    # A text with no parts has no schema: it is one unit titled as the work.
    schema = (
        data.get("schema")
        or merged.get("schema")
        or {"heTitle": merged["heTitle"], "enTitle": merged["title"]}
    )
    units = [
        entry
        for unit in schema_units(schema, data["text"], [], [])
        if (entry := build_unit(unit, merged["heTitle"], merged["title"]))
    ]
    if not units:
        raise SystemExit(f"{spec.title}: no text found")
    names = [unit["he"] for unit in units]
    if len(set(names)) != len(names):
        raise SystemExit(f"{spec.title}: unit names are not unique")
    for unit in units:
        print(f"  {unit['en']:<40} {len(unit['sections']):>5} sections", file=sys.stderr)

    return {
        "book": spec.id,
        # The book's default is how its largest unit is cited: a short introduction
        # that happens to come first must not decide it.
        "citationScheme": max(units, key=lambda unit: len(unit["sections"]))["citationScheme"],
        "source": SOURCE,
        "textSource": spec.text_source,
        "license": data["license"],
        "versionTitle": version,
        "tractateCount": len(units),
        "wordCount": count_words(units),
        "tractates": units,
    }


def write_dataset(path: Path, dataset: dict[str, Any]) -> None:
    """Write ``dataset`` gzipped.

    The header fields must stay ahead of ``tractates``: ``app.books.read_header``
    reads them without parsing the whole file.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(dataset, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with gzip.open(path, "wb", compresslevel=9) as handle:
        handle.write(payload)
    size_mb = path.stat().st_size / 1024 / 1024
    print(
        f"\nWrote {path}: {dataset['tractateCount']} units, "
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
