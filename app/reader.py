"""Shaping one page of a book for reading: its text, its citation and where to go next.

``app.read_store`` fetches the page; this adds what a reader needs around it. Pure
functions, so they are tested without an archive.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from .hebrew import he_number
from .read_search import ReadHit
from .read_store import SECTIONS_PER_BLOCK, BookInfo, Page, UnitInfo

SEFARIA = "https://www.sefaria.org/"


def neighbour(book: BookInfo, unit_index: int, page: int, step: int) -> dict[str, Any] | None:
    """The page before (``step`` -1) or after (+1), crossing into the next unit.

    Returns:
        ``{"unit": Hebrew name, "page": number}``, or ``None`` at either end of the book.
    """
    pages = book.units[unit_index].pages
    position = pages.index(page) + step
    if 0 <= position < len(pages):
        return {"unit": book.units[unit_index].he, "page": pages[position]}
    other = unit_index + step
    while 0 <= other < len(book.units):
        if book.units[other].pages:
            target = book.units[other]
            return {"unit": target.he, "page": target.pages[-1 if step < 0 else 0]}
        other += step
    return None


def page_range(unit: UnitInfo, page: int, sections: Page) -> tuple[int, int]:
    """The numbers a page starts and ends at: its chapter, or its block's first and last section."""
    if unit.page_kind == "chapter":
        return page, page
    return sections.sections[0][0][0], sections.sections[-1][0][0]


def section_label(unit: UnitInfo, ref: tuple[int, ...]) -> str:
    """How a section is numbered inside its page: its own number, as Hebrew numerals."""
    return he_number(ref[0] if unit.page_kind == "block" else ref[1])


def align_commentary(
    base: Page, comments: Page | None, commentary_id: str | None = None
) -> tuple[dict[int, list[dict[str, str]]], list[dict[str, str]]]:
    """Put a commentary's comments under the sections of the page they are on.

    Two ways, by what the commentary and the text give. Where the text's markers say which
    comments hang on each section (``base.notes`` has ``commentary_id``), they are put there
    by number. Otherwise a comment is numbered ``(chapter, section, n)`` and belongs under the
    section of the base page with the same second number.

    Args:
        base: The page of the book that is commented on, numbered ``(chapter, section, ...)``.
        comments: The same chapter of the commentary, or ``None`` if it has none.
        commentary_id: The commentary's book id, to find its markers in ``base``.

    Returns:
        ``(by_section, unaligned)``: the comments under each section number, and those that
        no marker names, that name a section the page lacks, or that are not numbered by
        section at all, each with a label that says where it is on.
    """
    placed: dict[int, int] = {}
    for index, (ref, _) in enumerate(base.sections):
        for number in base.notes.get(index, {}).get(commentary_id or "", ()):
            placed.setdefault(number, ref[1])
    sections = {ref[1] for ref, _ in base.sections if len(ref) > 1}
    by_section: dict[int, list[dict[str, str]]] = {}
    unaligned: list[dict[str, str]] = []
    for ref, text in comments.sections if comments else ():
        if placed:
            number = ref[-1]
            comment = {"label": he_number(number), "text": text}
            if number in placed:
                by_section.setdefault(placed[number], []).append(comment)
            else:
                unaligned.append(comment)
        elif len(ref) < 3:
            unaligned.append({"label": "", "text": text})
        elif ref[1] in sections:
            by_section.setdefault(ref[1], []).append({"label": he_number(ref[2]), "text": text})
        else:
            label = f"{he_number(ref[1])}:{he_number(ref[2])}"
            unaligned.append({"label": label, "text": text})
    return by_section, unaligned


def hit_json(book: BookInfo, hit: ReadHit) -> dict[str, Any]:
    """The API's answer for one match of a search in a book.

    Args:
        book: The book that was searched.
        hit: The match.
    """
    unit = book.units[hit.unit_index]
    label = section_label(unit, hit.ref)
    place = f"{he_number(hit.ref[0])}, {label}" if unit.page_kind == "chapter" else label
    return {
        "unit": {"he": unit.he, "en": unit.en},
        "page": hit.page,
        "ref": list(hit.ref),
        "label": label,
        "citation": f"{unit.he} {place}",
        "kind": hit.kind,
        "before": hit.before,
        "match": hit.match,
        "after": hit.after,
    }


def page_of(unit: UnitInfo, ref: Sequence[int]) -> int:
    """The page of the reader a section is on: its chapter, or its block of sections."""
    if unit.page_kind == "chapter":
        return ref[0]
    return (ref[0] - 1) // SECTIONS_PER_BLOCK + 1


def page_json(
    book: BookInfo,
    unit_index: int,
    page: int,
    content: Page,
    commentaries: Sequence[tuple[BookInfo, int]] = (),
) -> dict[str, Any]:
    """The API's answer for one page.

    Args:
        book: The book the page is in.
        unit_index: Which unit of the book.
        page: The page number.
        content: The page's text, from the read store.
        commentaries: The commentaries on this unit, from the read store.
    """
    unit = book.units[unit_index]
    first, last = page_range(unit, page, content)
    span_he = he_number(first) if first == last else f"{he_number(first)}–{he_number(last)}"
    span_en = str(first) if first == last else f"{first}–{last}"
    slug = unit.sefaria_title.replace(" ", "_")
    return {
        "book": {"id": book.id, "he": book.he, "en": book.en, "group": book.group},
        "unit": {"he": unit.he, "en": unit.en},
        "page": page,
        "citation": f"{unit.he} {span_he}",
        "citationEn": f"{unit.en} {span_en}",
        "sefariaUrl": f"{SEFARIA}{slug}.{first}",
        "sections": [
            {"ref": list(ref), "label": section_label(unit, ref), "text": text}
            for ref, text in content.sections
        ],
        "commentaries": [
            {"id": found.id, "he": found.he, "en": found.en} for found, _ in commentaries
        ],
        "prev": neighbour(book, unit_index, page, -1),
        "next": neighbour(book, unit_index, page, 1),
        "license": unit.page_licenses.get(page) or unit.license or book.license,
        "textSource": book.text_source,
        "source": book.source,
    }
