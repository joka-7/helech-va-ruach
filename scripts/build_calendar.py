"""Write ``static/calendar/<cycle>.json`` and ``cycles.json``: the cycles and their days.

Both ship with the page. The calendar of the daily view needs a short label for every day of a
month. Shipping them means a month opens at once, offline and while the server is asleep;
``/api/daily/month`` gives the same labels and stays as the fallback. ``tests/test_build_calendar.py`` fails when a file no
longer matches the books, so rebuild after changing the archives:

    python scripts/build_calendar.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.daily import DailyStudy  # noqa: E402
from app.read_store import ReadStore  # noqa: E402

OUT = ROOT / "static" / "calendar"


def cycle_calendar(study: DailyStudy, cycle_id: str) -> dict[str, list[str]]:
    """Every day the cycle has a reading for, as ``{date: [Hebrew label, English label]}``.

    The label is the first portion of the day, as ``/api/daily/month`` gives it.

    Raises:
        UnknownCycleError: If the cycle does not exist.
    """
    first = study.first_day
    last = study.last_reading_day(cycle_id)
    days: dict[str, list[str]] = {}
    year, month = first.year, first.month
    while (year, month) <= (last.year, last.month):
        for day, portions in study.month(cycle_id, year, month):
            if portions:
                days[day.isoformat()] = [portions[0].label_he, portions[0].label_en]
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return days


def cycles_index(study: DailyStudy) -> dict[str, list[dict[str, object]]]:
    """The cycles and the dates each has readings for, as ``/api/daily/cycles`` gives them."""
    return {
        "cycles": [
            {
                "id": cycle.id,
                "he": cycle.he,
                "en": cycle.en,
                "books": list(cycle.books),
                "firstDay": study.first_day.isoformat(),
                "lastDay": study.last_reading_day(cycle.id).isoformat(),
            }
            for cycle in study.cycles()
        ]
    }


def render_cycles(index: dict[str, list[dict[str, object]]]) -> str:
    """The cycles file's text, in the order the API lists them."""
    return json.dumps(index, ensure_ascii=False, separators=(",", ":"))


def render(days: dict[str, list[str]]) -> str:
    """The file's text: compact, in date order, so a rebuild changes only what changed."""
    return json.dumps({"days": days}, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def main() -> None:
    """Write one file per cycle."""
    study = DailyStudy(ReadStore(ROOT / "data" / "read"))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cycles.json").write_text(render_cycles(cycles_index(study)), encoding="utf-8")
    for cycle in study.cycles():
        path = OUT / f"{cycle.id}.json"
        path.write_text(render(cycle_calendar(study, cycle.id)), encoding="utf-8")
        print(f"Wrote {path}", file=sys.stderr)


if __name__ == "__main__":
    main()
