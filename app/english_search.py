"""Search in the English translations of the books, through an index kept in a file on disk.

``data/read-en/<book id>.zip`` holds a book's translation a page at a time. This module builds,
from one, a SQLite full-text (FTS5) file and asks it which sections hold a word or phrase. The
index is read from disk by each query and never held in memory, so it costs the server (run
close to its memory limit, see ``app/memory_guard.py``) almost nothing but disk. A book's file
is built on its first search and kept in a cache directory; it is rebuilt when the archive
changes.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import sqlite3
import tempfile
import threading
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .citation import Ref
from .corpus import Corpus

WORD = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?")
SCHEMA_VERSION = 1


class EnglishSearchError(Exception):
    """The English index cannot be built or read; the message says why."""


@dataclass(frozen=True)
class EnglishHit:
    """One section of a translated page that holds the searched words."""

    unit: int  # the unit's index in the Hebrew archive
    page: int
    ref: Ref


def query_words(raw: str) -> tuple[str, ...]:
    """The words of an English query, lower-cased; punctuation and quotes are dropped."""
    return tuple(word.lower() for word in WORD.findall(raw))


def _match_expression(words: tuple[str, ...]) -> str:
    # Quoted, so that nothing a visitor types can be read as FTS5 syntax.
    return '"' + " ".join(words) + '"'


def _sections(path: Path) -> Iterator[tuple[int, int, Ref, str]]:
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if name == "header.json":
                continue
            unit, _, page = name.removesuffix(".json").partition("/")
            for ref, text in json.loads(archive.read(name))["sections"]:
                if text:
                    yield int(unit), int(page), tuple(ref), text


class EnglishSearchIndex:
    """A word-and-phrase search over the translated books, backed by one file a book."""

    def __init__(self, directory: Path, cache_dir: Path | None = None):
        """Say where the translations are and where the index files are kept; builds nothing.

        Args:
            directory: Holds ``<book id>.zip`` for each translated book.
            cache_dir: Where the index files live; the system's temporary directory by default.
        """
        self._directory = directory
        self._cache = cache_dir if cache_dir is not None else Path(tempfile.gettempdir())
        self._lock = threading.Lock()
        self._ready: set[str] = set()

    def _archive(self, book: str) -> Path:
        return self._directory / f"{book}.zip"

    def available(self, book: str) -> bool:
        """Whether the book has a translation to search."""
        return re.fullmatch(r"[a-z0-9-]+", book) is not None and self._archive(book).is_file()

    def _path(self, book: str) -> Path:
        return self._cache / f"helech-va-ruach-en-{book}.sqlite"

    def _stamp(self, book: str) -> str:
        stat = self._archive(book).stat()
        return f"{SCHEMA_VERSION}:{stat.st_size}:{stat.st_mtime_ns}"

    def _is_current(self, book: str) -> bool:
        path = self._path(book)
        if not path.is_file():
            return False
        try:
            with contextlib.closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as db, db:
                row = db.execute("SELECT value FROM meta WHERE key = 'stamp'").fetchone()
        except sqlite3.Error:
            return False
        return bool(row) and row[0] == self._stamp(book)

    def _build(self, book: str) -> None:
        path = self._path(book)
        partial = path.with_suffix(f".{os.getpid()}.part")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            partial.unlink(missing_ok=True)
            with contextlib.closing(sqlite3.connect(partial)) as db, db:
                db.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
                db.execute(
                    "CREATE TABLE para (id INTEGER PRIMARY KEY, unit INTEGER NOT NULL,"
                    " page INTEGER NOT NULL, ref TEXT NOT NULL)"
                )
                db.execute(
                    "CREATE VIRTUAL TABLE fts USING fts5(text, content='',"
                    " tokenize='porter unicode61 remove_diacritics 2')"
                )
                for row_id, (unit, page, ref, text) in enumerate(
                    _sections(self._archive(book)), start=1
                ):
                    db.execute(
                        "INSERT INTO para VALUES (?, ?, ?, ?)",
                        (row_id, unit, page, json.dumps(ref)),
                    )
                    db.execute("INSERT INTO fts (rowid, text) VALUES (?, ?)", (row_id, text))
                db.execute("INSERT INTO meta VALUES ('stamp', ?)", (self._stamp(book),))
            os.replace(partial, path)
        except (OSError, sqlite3.Error, zipfile.BadZipFile, KeyError, ValueError) as exc:
            with contextlib.suppress(OSError):
                partial.unlink(missing_ok=True)
            raise EnglishSearchError(f"{book}: {exc!r}") from exc

    def _ensure(self, book: str) -> None:
        if book in self._ready:
            return
        with self._lock:
            if book not in self._ready:
                if not self._is_current(book):
                    self._build(book)
                self._ready.add(book)

    def paragraph(self, book: str, hit: EnglishHit) -> str | None:
        """The English text of a hit, read from the archive; ``None`` if it is not there."""
        with zipfile.ZipFile(self._archive(book)) as archive:
            try:
                member = archive.read(f"{hit.unit}/{hit.page}.json")
            except KeyError:
                return None
        return next(
            (text for ref, text in json.loads(member)["sections"] if tuple(ref) == hit.ref), None
        )

    def search(
        self, book: str, words: tuple[str, ...], unit: int | None, limit: int, offset: int
    ) -> tuple[int, list[EnglishHit]]:
        """The sections of a book that hold ``words`` as a phrase, in reading order.

        Args:
            book: The book's id.
            words: The query's words, from :func:`query_words`; a word matches its other
                forms too ("love" finds "loves").
            unit: Only the unit with this index in the Hebrew archive, or ``None`` for all.
            limit: How many hits to return.
            offset: How many hits to skip first.

        Returns:
            The total number of sections that match, and the requested slice of them.

        Raises:
            EnglishSearchError: If the index cannot be built or read.
        """
        if not words or not self.available(book):
            return 0, []
        self._ensure(book)
        where = "fts MATCH ?" + (" AND para.unit = ?" if unit is not None else "")
        args: list[object] = [_match_expression(words)]
        if unit is not None:
            args.append(unit)
        join = "FROM fts JOIN para ON para.id = fts.rowid"
        try:
            with (
                contextlib.closing(
                    sqlite3.connect(f"file:{self._path(book)}?mode=ro", uri=True)
                ) as db,
                db,
            ):
                db.execute("PRAGMA cache_size = -2000")
                total = db.execute(f"SELECT count(*) {join} WHERE {where}", args).fetchone()[0]
                rows = db.execute(
                    f"SELECT para.unit, para.page, para.ref {join}"
                    f" WHERE {where} ORDER BY para.id LIMIT ? OFFSET ?",
                    [*args, limit, offset],
                ).fetchall()
        except sqlite3.Error as exc:
            raise EnglishSearchError(repr(exc)) from exc
        return total, [EnglishHit(u, p, tuple(json.loads(r))) for u, p, r in rows]


def kwic(text: str, words: tuple[str, ...], before: int, after: int) -> tuple[str, str, str]:
    """A section's words around the first place the query is found.

    A word of the query matches a word of the text that starts with its first letters, which
    is how a stemmed match ("loves" for "love") is found again to be shown.

    Args:
        text: The section.
        words: The query's words.
        before: How many words to show before the match.
        after: How many words to show after it.

    Returns:
        The words before, the match and the words after; the match is empty if it is not found
        (the section's opening is then the context after).
    """
    tokens = text.split()
    stems = [word[: max(3, len(word) - 2)] for word in words]
    plain = [token.lower() for token in tokens]

    def starts_at(position: int) -> bool:
        window = plain[position : position + len(stems)]
        return len(window) == len(stems) and all(
            re.sub(r"^\W+", "", token).startswith(stem)
            for token, stem in zip(window, stems, strict=True)
        )

    start = next((i for i in range(len(tokens)) if starts_at(i)), None)
    if start is None:
        return "", "", " ".join(tokens[:after])
    end = start + len(stems)
    return (
        " ".join(tokens[max(0, start - before) : start]),
        " ".join(tokens[start:end]),
        " ".join(tokens[end : end + after]),
    )


def empty_group(raw: str) -> dict[str, Any]:
    """A result group with no results, for a query that has nothing to search."""
    return {
        "query": raw.strip(),
        "isPhrase": len(query_words(raw)) > 1,
        "total": 0,
        "exactTotal": 0,
        "prefixTotal": 0,
        "results": [],
    }


def english_group(
    index: EnglishSearchIndex,
    corpus: Corpus,
    unit_name: Callable[[int], str],
    raw: str,
    unit_filter: int | None,
    before: int,
    after: int,
    limit: int,
    offset: int,
) -> dict[str, Any]:
    """One English query's result group, shaped like a Hebrew one (``search_one``).

    Each result is a section of the translation shown with its words around the match; its
    Hebrew section, location and citation come from ``corpus`` (a result carries
    ``"lang": "en"``, so the page knows the context is English).

    Args:
        index: The English index.
        corpus: The book, which the translation is lined up with.
        unit_name: The Hebrew name of the unit with a given index in the Hebrew archive.
        raw: The query as typed.
        unit_filter: Only this unit's index, or ``None``.
        before: Words of context before the match.
        after: Words of context after it.
        limit: Results to return.
        offset: Results to skip first.

    Raises:
        EnglishSearchError: If the index cannot be built or read.
    """
    words = query_words(raw)
    total, hits = index.search(corpus.book, words, unit_filter, limit, offset)
    results = []
    for hit in hits:
        unit = corpus.unit_by_name(unit_name(hit.unit))
        english = index.paragraph(corpus.book, hit)
        found = unit.segments_under(hit.ref) if unit else []
        if unit is None or english is None or not found:
            continue
        segment = found[0][1]
        ahead, match, behind = kwic(english, words, before, after)
        results.append(
            {
                "book": corpus.book,
                "lang": "en",
                "kind": "exact",
                "before": ahead,
                "match": match,
                "after": behind,
                "unit": {"he": unit.he, "en": unit.en},
                "work": {"he": unit.work_he, "en": unit.work_en},
                "ref": list(unit.ref_at(segment.start)),
                **unit.ref_fields(segment.start),
                "citation": unit.citation(segment.start),
                "citationEn": unit.citation_en(segment.start),
                "sefariaUrl": unit.sefaria_url(segment.start),
                "fullParagraph": segment.text,
            }
        )
    return {
        "query": raw.strip(),
        "isPhrase": len(words) > 1,
        "total": total,
        "exactTotal": total,
        "prefixTotal": 0,
        "results": results,
    }
