#!/usr/bin/env python3
"""Build the English translations the reader lays over a book's Hebrew.

Each is written as ``data/read-en/<id>.zip``: a ``header.json`` and one member per page,
``<unit index>/<page>.json``, laid out like the reading archive in ``data/read/`` so a page
of the translation is the page of the Hebrew with the same numbers. The unit index is the
Hebrew archive's, and a translated section is matched to the Hebrew by its ref.

A book is written only when its translation covers at least ``MIN_COVERAGE`` of the Hebrew
sections by ref, so a translation of a different division of the text, or of a few chapters,
leaves the book in Hebrew. For each text the translation with the earliest allowed license
in ``ENGLISH_LICENSES`` is used.

    python -m scripts.build_english --book kitzur-shulchan-arukh   # or --book all

Source : https://github.com/Sefaria/Sefaria-Export
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import zipfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from scripts.build_dataset import (
    DATA_DIR,
    EXPORT,
    SPECS,
    BookSpec,
    book_targets,
    build_unit,
    fetch_json,
    pick_version,
    raw_word_count,
    schema_units,
    split_pages,
    version_file,
)

OUTPUT_DIR = DATA_DIR / "read-en"
# Best first. Sefaria's translations are the community's and publishers', so CC-BY and CC-BY-NC
# are common beside the public domain; each page's license is shown with it.
ENGLISH_LICENSES = ("Public Domain", "CC0", "CC-BY", "CC-BY-SA", "CC-BY-NC")
MIN_COVERAGE = 0.5


class EnglishBuildError(Exception):
    """A book's translation cannot be built; the message says why."""


def hebrew_sections(book_id: str) -> dict[str, dict[tuple[int, ...], int]]:
    """The Hebrew archive's units: ``{unit Hebrew name: {ref: unit index}}`` as refs per unit.

    Returns:
        ``{unit name: {ref: unit index}}`` for every section of the book's reading archive.

    Raises:
        EnglishBuildError: If the book has no reading archive.
    """
    path = DATA_DIR / "read" / f"{book_id}.zip"
    if not path.is_file():
        raise EnglishBuildError(f"{book_id}: no reading archive at {path}")
    found: dict[str, dict[tuple[int, ...], int]] = {}
    with zipfile.ZipFile(path) as archive:
        header = json.loads(archive.read("header.json"))
        for index, unit in enumerate(header["units"]):
            refs = found.setdefault(unit["he"], {})
            for page in unit["pages"]:
                rows = json.loads(archive.read(f"{index}/{page}.json"))["sections"]
                refs.update({tuple(row[0]): index for row in rows})
    return found


def english_units(leaf: dict[str, Any]) -> list[dict[str, Any]]:
    """One text's English units, shaped as the Hebrew ones are, with the version's license.

    Raises:
        EnglishBuildError: If the text has no English version with an allowed license.
    """
    title = leaf["title"]
    base = f"{EXPORT}/json/" + urllib.parse.quote("/".join([*leaf["categories"], title]))
    try:
        merged = fetch_json(f"{base}/English/merged.json")
    except SystemExit as exc:  # fetch_json stops with the address on any HTTP error
        raise EnglishBuildError(f"{title}: no English text") from exc
    fetched: dict[str, dict[str, Any]] = {}
    candidates = []
    for entry in merged["versions"]:
        version = entry[0]
        try:
            fetched[version] = fetch_json(f"{base}/English/{version_file(version)}")
        except SystemExit:
            continue
        data = fetched[version]
        candidates.append((version, data.get("license"), raw_word_count(data.get("text"))))
    try:
        version, license_name = pick_version(candidates, ENGLISH_LICENSES, None)
    except ValueError as exc:
        raise EnglishBuildError(f"{title}: {exc}") from exc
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
    try:
        units = [
            build_unit(unit, "", "")
            for unit in schema_units(schema, data["text"], [], [], lenient=True)
        ]
    except ValueError as exc:
        raise EnglishBuildError(f"{title}: {exc}") from exc
    built = [unit for unit in units if unit is not None]
    for unit in built:
        unit["version"] = version
        unit["license"] = license_name
    return built


def match_units(
    translated: Sequence[dict[str, Any]], hebrew: Mapping[str, Mapping[tuple[int, ...], int]]
) -> tuple[dict[int, dict[str, Any]], int]:
    """Keep each translated unit's sections that the Hebrew has the same ref for.

    Args:
        translated: English units, as :func:`english_units` gives them.
        hebrew: The Hebrew archive's refs by unit name, as :func:`hebrew_sections` gives them.

    Returns:
        ``({Hebrew unit index: the unit with only the matching sections}, matched count)``.
    """
    kept: dict[int, dict[str, Any]] = {}
    matched = 0
    for unit in translated:
        refs = hebrew.get(unit["he"])
        if not refs:
            continue
        sections = [section for section in unit["sections"] if tuple(section["ref"]) in refs]
        if sections:
            index = next(iter(refs.values()))
            kept[index] = {**unit, "sections": sections}
            matched += len(sections)
    return kept, matched


def write_english_archive(path: Path, spec: BookSpec, kept: Mapping[int, dict[str, Any]]) -> None:
    """Write ``header.json`` and a member per page of each translated unit."""
    units = []
    members: list[tuple[str, str]] = []
    for index, unit in sorted(kept.items()):
        pages = split_pages(unit)
        units.append(
            {
                "index": index,
                "he": unit["he"],
                "version": unit["version"],
                "license": unit["license"],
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
    header = {"id": spec.id, "units": units}
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        archive.writestr(
            "header.json", json.dumps(header, ensure_ascii=False, separators=(",", ":"))
        )
        for name, body in members:
            archive.writestr(name, body)


def build_book_english(spec: BookSpec, toc: Sequence[dict[str, Any]]) -> tuple[int, int]:
    """Build one book's translation archive.

    Returns:
        ``(matched sections, Hebrew sections)``.

    Raises:
        EnglishBuildError: If there is no usable translation, or it covers too little.
    """
    hebrew = hebrew_sections(spec.id)
    total = sum(len(refs) for refs in hebrew.values())
    kept: dict[int, dict[str, Any]] = {}
    matched = 0
    for leaf, _ in book_targets(spec, toc):
        try:
            units = english_units(leaf)
        except EnglishBuildError as exc:
            print(f"  {exc}", file=sys.stderr)
            continue
        found, count = match_units(units, hebrew)
        kept.update(found)
        matched += count
    if matched < MIN_COVERAGE * total:
        raise EnglishBuildError(f"{spec.id}: English covers {matched} of {total} sections")
    write_english_archive(OUTPUT_DIR / f"{spec.id}.zip", spec, kept)
    return matched, total


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build books' English archives under data/read-en/."
    )
    parser.add_argument("--book", nargs="+", required=True, metavar="ID", help="ids, or 'all'")
    args = parser.parse_args(argv)
    ids = list(SPECS) if args.book == ["all"] else args.book
    unknown = [book for book in ids if book not in SPECS]
    if unknown:
        parser.error(f"not in the catalog: {unknown}")
    toc = fetch_json(f"{EXPORT}/table_of_contents.json")
    left_out = []
    for book_id in ids:
        try:
            matched, total = build_book_english(SPECS[book_id], toc)
        except EnglishBuildError as exc:
            left_out.append(str(exc))
            print(f"{book_id}: left out ({exc})", file=sys.stderr)
            continue
        print(f"{book_id}: {matched}/{total} sections", file=sys.stderr)
    print(f"\n{len(ids) - len(left_out)} written, {len(left_out)} left out", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
