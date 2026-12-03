#!/usr/bin/env python3
"""Write ``static/daily/<cycle>.json``: the next weeks of each daily cycle, with their pages.

A file holds what ``GET /api/daily`` answers for each day of the window and what ``GET /api/read``
answers for each page those days name. The page reads it first, so the daily view opens, and the
pages of the days ahead are kept on the device, without the server: it may be asleep or never
wake. A day or page outside the window is asked of the API as before, so build again to move the
window on.

    python scripts/build_daily_window.py
"""

from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

WINDOW_DAYS = 45
OUT = ROOT / "static" / "daily"


def page_key(portion: dict[str, Any]) -> str:
    """The key a page is stored under: ``book|unit|page``, as the reader saves it."""
    return f"{portion['book']}|{portion['unit']}|{portion['page']}"


def window_dates(first: date, days: int) -> list[date]:
    """``days`` consecutive dates from ``first``."""
    return [first + timedelta(days=offset) for offset in range(days)]


def main() -> int:
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)
    first = date.today()
    OUT.mkdir(exist_ok=True)
    for stale in OUT.glob("*.json"):
        stale.unlink()
    cycles = client.get("/api/daily/cycles").json()["cycles"]
    total = 0
    for cycle in cycles:
        days: dict[str, Any] = {}
        pages: dict[str, Any] = {}
        for day in window_dates(first, WINDOW_DAYS):
            answer = client.get(
                "/api/daily", params={"cycle": cycle["id"], "date": day.isoformat()}
            )
            if answer.status_code == 400:
                continue  # a day the cycle has no reading for
            if answer.status_code != 200:
                raise SystemExit(f"{cycle['id']} {day}: HTTP {answer.status_code}")
            body = answer.json()
            days[day.isoformat()] = {"portions": body["portions"]}
            for portion in body["portions"]:
                if (
                    not (portion.get("book") and portion.get("available"))
                    or page_key(portion) in pages
                ):
                    continue
                params = {"book": portion["book"], "unit": portion["unit"], "page": portion["page"]}
                read = client.get("/api/read", params=params)
                if read.status_code != 200:
                    raise SystemExit(f"{page_key(portion)}: HTTP {read.status_code}")
                pages[page_key(portion)] = read.json()
        target = OUT / f"{cycle['id']}.json"
        text = json.dumps(
            {"builtOn": first.isoformat(), "days": days, "pages": pages},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        target.write_text(text, encoding="utf-8")
        total += len(text.encode("utf-8"))
        print(f"{cycle['id']:<24} {len(days):>3} days {len(pages):>4} pages", file=sys.stderr)
    print(f"Wrote {len(cycles)} files, {total / 1048576:.1f} MB", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
