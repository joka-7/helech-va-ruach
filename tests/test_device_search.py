"""The Android app's search (mobile/src/device-search.js) answers as the server does."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from app.corpus import load_corpus
from app.search import Query, search

ROOT = Path(__file__).resolve().parent.parent
RUNNER = ROOT / "mobile" / "tests" / "run-device-search.mjs"
ENABLED = re.search(
    r"- key: ENABLED_BOOKS\n\s+value: (\S+)", (ROOT / "render.yaml").read_text(encoding="utf-8")
)[1]  # type: ignore[index]

# Words, endings that take prefixes, phrases, abbreviations, niqqud, several terms, filters, paging.
CASES: list[tuple[str, dict[str, object]]] = [
    ("שבת", {}),
    ("רמב״ם", {"limit": 200, "offset": 10}),
    ("אמר רבי", {"before": 12, "after": 1}),
    ("שַׁבָּת", {}),
    ("בָּרוּךְ אַתָּה", {"limit": 10}),
    ("מים, אור; תפלה", {"limit": 5}),
    ("לא", {"offset": 400}),
    ("אין כזו מילה בכלל", {}),
]
DATA_FILES = [f"{book}.json.gz" for book in re.findall(r"[a-z-]+", ENABLED)]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")
@pytest.mark.parametrize("data_file", DATA_FILES)
def test_device_search_matches_the_server(data_file: str) -> None:
    corpus = load_corpus(ROOT / "data" / data_file)
    cases = [*CASES, ("את", {"unit": corpus.units[-1].he, "limit": 7})]
    expected = []
    for raw, options in cases:
        options = dict(options)
        if "unit" in options:
            options["unit_filter"] = options.pop("unit")
        queries = [Query.parse(part) for part in raw.replace(";", ",").split(",")]
        expected.append(search(corpus, queries, **options))  # type: ignore[arg-type]

    run = subprocess.run(
        [
            "node",
            str(RUNNER),
            str(ROOT / "data" / data_file),
            json.dumps(cases, ensure_ascii=False),
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
    )

    for (raw, _), want, got in zip(cases, expected, json.loads(run.stdout), strict=True):
        assert got == want, raw


def test_offline_book_lists_match_the_server() -> None:
    run = subprocess.run(
        [sys.executable, "-m", "scripts.build_offline_api", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert run.returncode == 0, run.stdout + run.stderr


def test_the_app_carries_the_books_the_server_searches() -> None:
    source = (ROOT / "mobile" / "src" / "device-answer.js").read_text(encoding="utf-8")
    listed = re.search(r"DEVICE_BOOKS = \[([^\]]*)\]", source)

    assert listed is not None
    assert re.findall(r'"([^"]+)"', listed[1]) == ENABLED.split(",")
