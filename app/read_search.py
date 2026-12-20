"""Searching inside one readable book, by scanning its pages.

The searchable corpus lives in memory (``app/corpus.py``) and holds only a few books; the
rest are read a page at a time from their archives. This finds a word or phrase in one of
those, the way ``app/search.py`` does in the corpus: the first word may carry an attached
prefix (ו/ה/ב/כ/ל/מ/ש), every later word must match exactly.
"""

from __future__ import annotations

from collections.abc import Generator, Sequence
from contextlib import closing
from dataclasses import dataclass

from .hebrew import ABBREVIATION_MARKS, MARKS, has_marks, normalize_finals, pointed_form, tokenize
from .read_store import ReadStore
from .search import Query

DEFAULT_LIMIT = 30
MAX_LIMIT = 100
# The deepest "show more" a request may ask for; past it a search only scans the book.
MAX_OFFSET = 10_000


@dataclass(frozen=True)
class ReadHit:
    """One match, and where it is in the book."""

    unit_index: int
    page: int
    ref: tuple[int, ...]
    kind: str  # "exact", or "withPrefix" when the first word carries an attached prefix
    before: str
    match: str
    after: str


def _pointing_agrees(
    printed: Sequence[str], pointed: Sequence[str | None], first_is_exact: bool
) -> bool:
    """Whether the printed words carry the vocalization the query typed.

    Only words the user pointed are checked. A word the page prints without niqqud
    agrees with every vocalization, since many books are unpointed. A first word that
    is allowed an attached prefix is matched at its end.
    """
    for offset, wanted in enumerate(pointed):
        if wanted is None or not has_marks(printed[offset]):
            continue
        word = pointed_form(printed[offset])
        if offset == 0 and not first_is_exact:
            if not word.endswith(wanted):
                return False
        elif word != wanted:
            return False
    return True


def find_in_text(
    text: str,
    words_norm: tuple[str, ...],
    before: int,
    after: int,
    pointed: Sequence[str | None] = (),
) -> list[tuple[str, str, str, str]]:
    """The matches of a query in one text.

    Args:
        text: The text to search.
        words_norm: The query's words, as ``app.hebrew.words`` normalizes them.
        before: How many words to show before a match.
        after: How many words to show after it.
        pointed: The niqqud the query typed, per word (``Query.pointed``); empty for none.

    Returns:
        ``(kind, words before, matched words, words after)`` for each match, in reading order.
    """
    # Most texts have none of the words, and splitting one into words costs far more than this.
    plain = normalize_finals(ABBREVIATION_MARKS.sub("", MARKS.sub("", text)))
    if not all(word in plain for word in words_norm):
        return []
    tokens = tokenize(text)
    raw = [word for word, _ in tokens]
    norm = [word for _, word in tokens]
    first, rest = words_norm[0], words_norm[1:]
    found: list[ReadHit] = []
    for start in range(len(norm) - len(words_norm) + 1):
        if (
            not norm[start].endswith(first)
            or tuple(norm[start + 1 : start + len(words_norm)]) != rest
        ):
            continue
        end = start + len(words_norm)
        is_exact = norm[start] == first
        if not _pointing_agrees(raw[start:end], pointed, first_is_exact=is_exact):
            continue
        found.append(
            (
                "exact" if is_exact else "withPrefix",
                " ".join(raw[max(0, start - before) : start]),
                " ".join(raw[start:end]),
                " ".join(raw[end : end + after]),
            )
        )
    return found


def _hits(
    store: ReadStore, book_id: str, query: Query, unit_index: int | None, context: int
) -> Generator[ReadHit]:
    for unit, page, content in store.scan(book_id, unit_index):
        for ref, text in content.sections:
            for kind, before, match, after in find_in_text(
                text, query.words_norm, context, context, query.pointed
            ):
                yield ReadHit(unit, page, ref, kind, before, match, after)


def search_book(
    store: ReadStore,
    book_id: str,
    query: Query,
    *,
    unit_index: int | None = None,
    context: int = 5,
    limit: int = DEFAULT_LIMIT,
    offset: int = 0,
) -> tuple[list[ReadHit], bool]:
    """Find a query in a book, or in one unit of it, in reading order.

    The scan stops once it has one match more than asked for, so a common word costs a
    few pages and not the whole book.

    Args:
        store: Where the book's pages are read from.
        book_id: The book to search.
        query: The parsed query.
        unit_index: Search only this unit.
        context: Words to show on each side of a match.
        limit: Matches to return.
        offset: Matches to skip first, for "show more".

    Returns:
        ``(matches, whether there are more after them)``.

    Raises:
        UnknownReadBookError: If there is no such book.
    """
    found: list[ReadHit] = []
    seen = 0
    # Closing the scan on an early stop releases its archive now, not when it is collected.
    with closing(_hits(store, book_id, query, unit_index, context)) as hits:
        for hit in hits:
            seen += 1
            if seen > offset + limit:
                return found, True
            # The skipped hits are only counted, so a large offset holds no more than a page.
            if seen > offset:
                found.append(hit)
    return found, False
