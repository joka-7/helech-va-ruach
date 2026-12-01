"""Give each catalog book the period it was written in, for the library's grouping by time.

Sefaria's index records when a work was composed (``compDate``), its era, and a short
description that usually names the century ("13th-century ..."). This reads those for every
book in ``scripts/catalog.json`` that has no ``period`` yet and writes the period, one of
``PERIODS``. A book Sefaria says too little about is listed on stderr, to be given a
``period`` by hand in the catalog. Run it after adding books:

    python scripts/fetch_periods.py
"""

from __future__ import annotations

import concurrent.futures
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "scripts" / "catalog.json"
PERIODS_FILE = ROOT / "data" / "periods.json"
SCHEMAS = "https://storage.googleapis.com/sefaria-export/schemas"

# The periods, earliest first, with the year each starts at.
PERIODS = (
    ("sages", -10_000),
    ("geonim", 700),
    ("rishonim", 1000),
    ("achronim", 1500),
    ("modern", 1800),
    ("contemporary", 1950),
)
# Sefaria's era codes, as a year inside the period they name, for a work with nothing finer.
ERA_YEAR = {"T": 100, "A": 300, "SG": 600, "GN": 850, "RI": 1250, "AH": 1700, "CO": 1980}


def period_of(year: int) -> str:
    """The period a year falls in."""
    return [name for name, start in PERIODS if year >= start][-1]


def century_year(description: str) -> int | None:
    """A year in the century a description names (``"13th-century work"`` is 1240), or ``None``.

    A little before the middle of the century, so a 20th-century work is not taken for one of
    the contemporary period (from 1950).
    """
    found = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)-century", description)
    return int(found.group(1)) * 100 - 60 if found else None


def year_of(schema: dict[str, Any]) -> int | None:
    """The year a work was written, from its Sefaria index: composition date, description, era."""
    comp = schema.get("compDate")
    if comp:
        return int(comp[0] if isinstance(comp, list) else comp)
    from_description = century_year(schema.get("enShortDesc") or "")
    if from_description is not None:
        return from_description
    return ERA_YEAR.get(schema.get("era") or "")


def fetch_schema(title: str) -> dict[str, Any] | None:
    """A text's Sefaria index, or ``None`` if the export has none under that title."""
    for candidate in (title, title.split(",")[0]):
        url = f"{SCHEMAS}/{urllib.parse.quote(candidate.replace(' ', '_'))}.json"
        try:
            with urllib.request.urlopen(url, timeout=30) as response:  # fixed https host
                schema: dict[str, Any] = json.load(response)
            return schema
        except urllib.error.URLError:
            continue
    return None


def write_periods_file(catalog: list[dict[str, Any]]) -> None:
    """Write ``data/periods.json``, ``{book id: period}``, which the app reads at startup.

    Raises:
        KeyError: If a book still has no ``period``.
    """
    periods = {entry["id"]: entry["period"] for entry in catalog}
    PERIODS_FILE.write_text(
        json.dumps(periods, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )


def main() -> None:
    """Fill in ``period`` for every book that lacks one."""
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    todo = [entry for entry in catalog if "period" not in entry and entry.get("texts")]

    def look(entry: dict[str, Any]) -> tuple[str, int | None]:
        schema = fetch_schema(entry["texts"][0])
        return entry["id"], year_of(schema) if schema else None

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        years = dict(pool.map(look, todo))
    unknown = []
    for entry in catalog:
        if entry["id"] in years:
            year = years[entry["id"]]
            if year is None:
                unknown.append(entry["id"])
            else:
                entry["period"] = period_of(year)
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    write_periods_file(catalog)
    print(f"Set the period of {len(years) - len(unknown)} books.", file=sys.stderr)
    if unknown:
        print("Give a `period` by hand to: " + ", ".join(unknown), file=sys.stderr)


if __name__ == "__main__":
    main()
