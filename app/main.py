"""FastAPI application.

Serves the JSON search API and, from ``static/``, the mobile web UI.

Historically those were always the same origin, so CORS never came up. The UI
is now *also* deployed to Vercel (see ``static/config.js`` for why -- in short,
a CDN has nothing to wake, so the page paints while this service is still
starting), which makes that copy cross-origin. Both deployments are served from
the same ``static/`` directory and the same routes below; the only difference is
the CORS allowlist a cross-origin caller has to pass.
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import ai
from .access_log import hide_visitor_details
from .body_limit import BodyLimitMiddleware
from .books import DEFAULT_BOOK, GROUPS, BookLibrary, UnknownBookError
from .client_errors import ClientErrorReport, log_client_error
from .corpus import Corpus
from .daily import DailyStudy, NoReadingError, Portion, UnknownCycleError
from .english_search import (
    EnglishSearchError,
    EnglishSearchIndex,
    empty_group,
    english_group,
    query_words,
)
from .feedback import (
    FeedbackConfig,
    FeedbackDeliveryError,
    FeedbackNotConfiguredError,
    FeedbackReport,
    file_feedback,
)
from .health import memory_report
from .memory_guard import MemoryGuard, MemoryPressureError
from .operator_token import operator_token_from_environ, presents_operator_token
from .process_memory import current_memory
from .rate_limit import (
    RateLimitConfig,
    RateLimiter,
    client_address,
    hop_address,
    retry_after_header,
)
from .read_search import DEFAULT_LIMIT as READ_DEFAULT_LIMIT
from .read_search import MAX_LIMIT as READ_MAX_LIMIT
from .read_search import MAX_OFFSET as READ_MAX_OFFSET
from .read_search import search_book
from .read_store import (
    PageNotFoundError,
    ReadStore,
    UnitNotFoundError,
    UnknownReadBookError,
)
from .reader import align_commentary, hit_json, page_json, page_of
from .search import (
    DEFAULT_CONTEXT,
    DEFAULT_LIMIT,
    MAX_CONTEXT,
    MAX_LIMIT,
    MIN_CONTEXT,
    find_proximity,
    search,
    search_one,
)
from .search import (
    Query as SearchQuery,
)
from .translation_store import TranslationStore

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# A term separator, same convention as פסוק לשם: comma (Latin or Arabic) or
# semicolon separates independent OR-searched terms.
SEPARATORS = ",،;"
MAX_QUERIES = 5


# Built at import, so a bad ENABLED_BOOKS or a missing data file stops the
# server at startup rather than failing a visitor's request.
memory_guard = MemoryGuard.from_environ(os.environ)
library = BookLibrary.from_environ(os.environ, memory_guard)
operator_token = operator_token_from_environ(os.environ)
read_store = ReadStore(
    DATA_DIR / "read",
    periods=json.loads((DATA_DIR / "periods.json").read_text(encoding="utf-8")),
)
translation_store = TranslationStore(DATA_DIR / "read-en")
english_index = EnglishSearchIndex(DATA_DIR / "read-en")
daily_study = DailyStudy(read_store)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Load and index the default book at boot, rather than on the first request."""
    corpus = library.corpus(library.default)
    # uvicorn configures only its own loggers; without this the app's INFO lines are dropped.
    logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s: %(message)s")
    hide_visitor_details()
    logger.info("Loaded %s tokens from %d units.", f"{len(corpus):,}", len(corpus.units))
    yield


app = FastAPI(
    title="הלך ורוח (Helech va-Ruach)",
    description=(
        "Search halakhah, mussar and Jewish thought for words, names, and phrases "
        "with surrounding context."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


# Innermost, so that a refused request still counts against the rate limit and carries the
# CORS and security headers.
app.add_middleware(BodyLimitMiddleware)

# Registered before CORS and the security headers so that they wrap it: a refused
# request still carries both. Only the API is limited; the page and its assets are not.
rate_limit_config = RateLimitConfig.from_environ(os.environ)
rate_limiter = RateLimiter(rate_limit_config, time.monotonic)
# A looser limit per last proxy address, which holds back a caller who forges a new
# first X-Forwarded-For entry on every request (app/rate_limit.py).
hop_limiter = RateLimiter(rate_limit_config.for_hops(), time.monotonic)


@app.middleware("http")
async def limit_api_rate(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Answer 429, with Retry-After, to a client past its share of API requests."""
    if not request.url.path.startswith("/api/"):
        return await call_next(request)
    peer = request.client.host if request.client else None
    forwarded_for = request.headers.get("x-forwarded-for")
    wait = rate_limiter.retry_after(client_address(forwarded_for, peer))
    # Only behind a proxy: there the last entry is the proxy's, not the caller's.
    if wait == 0 and forwarded_for:
        wait = hop_limiter.retry_after(hop_address(forwarded_for, peer))
    if wait > 0:
        return JSONResponse(
            status_code=429,
            headers={"Retry-After": retry_after_header(wait)},
            content={"error": "Too many requests; try again shortly.", "code": "rate_limited"},
        )
    return await call_next(request)


# Who may call this API from a browser on another origin.
#
# An explicit allowlist rather than "*", so an unrelated page can't use this
# API through its visitors' browsers. allow_credentials stays False -- this
# API has no cookies and no auth, so there is nothing for a credentialed
# cross-origin request to carry, and leaving it off is what lets the
# allowlist stay this simple.
#
# Override in the Render dashboard (ALLOWED_ORIGINS, comma-separated) when the
# frontend moves to a custom domain.
DEFAULT_ALLOWED_ORIGINS = (
    "https://helech-va-ruach.vercel.app,https://localhost,http://localhost:3000,http://127.0.0.1:3000"
)

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("ALLOWED_ORIGINS", DEFAULT_ALLOWED_ORIGINS).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    # Vercel gives every branch and every deploy its own preview hostname, so
    # those can't be listed one by one. Anchored at both ends, and to this
    # project's name, so it matches this app's previews and nothing else.
    allow_origin_regex=r"https://helech-va-ruach-[a-z0-9-]+\.vercel\.app",
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
    allow_credentials=False,
    # Cache the preflight, so POST /api/analyze/prompt doesn't pay an extra
    # round trip on every call. Only that POST triggers one at all -- the GET endpoints
    # send no custom headers, so they are "simple" requests.
    max_age=3600,
)


@app.middleware("http")
async def no_cache_static_assets(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Force revalidation on every load of the page and its static assets.

    Without this, a browser (or an intermediate cache) holding a cached copy
    of e.g. app.js from before a deploy can go on serving it indefinitely,
    since the URL never changes. "no-cache" still lets the browser keep its
    copy -- it just has to check with the server first (a cheap conditional
    request), so a change always takes effect on the very next load.
    """
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.endswith((".html", ".js", ".css")):
        response.headers["Cache-Control"] = "no-cache"
    return response


# The page keeps the visitor's AI keys and Google Drive token in localStorage, so no
# script but ours may run on it: scripts come only from this origin and Google's
# sign-in. Styles may be inline because the page injects <style> (the HTML exports,
# and the vendored daf renderer in shas-radar). connect-src stays open to any https
# origin and to localhost, because the AI settings take any provider's address,
# Ollama on this machine included. vercel.json sends the same headers for the copy
# on Vercel; a test keeps the two equal.
CONTENT_SECURITY_POLICY = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self' https://accounts.google.com/gsi/client",
        "style-src 'self' 'unsafe-inline' https://accounts.google.com/gsi/style",
        "font-src 'self'",
        "img-src 'self' data: blob: https:",
        "connect-src 'self' https: http://localhost:* http://127.0.0.1:*",
        "frame-src https://accounts.google.com/gsi/",
        "worker-src 'self'",
        "manifest-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)

SECURITY_HEADERS = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
}


@app.middleware("http")
async def security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Send ``SECURITY_HEADERS`` with every response, the API's included."""
    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    return response


def error(code: str, message: str) -> dict[str, str]:
    return {"code": code, "message": message}


def corpus_for(book: str) -> Corpus:
    """The corpus for a request's ``book``, or a 400 if there is no such book."""
    try:
        return library.corpus(book)
    except UnknownBookError:
        raise HTTPException(
            status_code=400, detail=error("unknown_book", "הספר המבוקש אינו קיים")
        ) from None


def split_terms(raw: str) -> list[str]:
    """The independent terms of a search box's text; a 400 if there are none or too many."""
    for separator in SEPARATORS[1:]:
        raw = raw.replace(separator, SEPARATORS[0])
    parts = [part.strip() for part in raw.split(SEPARATORS[0]) if part.strip()]

    if not parts:
        raise HTTPException(
            status_code=400, detail=error("empty", "יש להזין מילה, שם או ביטוי לחיפוש")
        )
    if len(parts) > MAX_QUERIES:
        raise HTTPException(
            status_code=400,
            detail=error("too_many", f"אפשר לחפש עד {MAX_QUERIES} מונחים בבת אחת"),
        )
    return parts


def parse_queries(raw: str) -> list[SearchQuery]:
    parts = split_terms(raw)
    try:
        return [SearchQuery.parse(part) for part in parts]
    except ValueError:
        raise HTTPException(
            status_code=400, detail=error("invalid_query", "יש להזין טקסט באותיות עבריות")
        ) from None


@app.get("/api/health")
def health(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Liveness check that also reports what corpus is loaded.

    ``commit`` echoes Render's own RENDER_GIT_COMMIT env var (set
    automatically on every deploy) so the footer can show which commit is
    actually running -- a plain, unambiguous way to tell whether a given
    fix has really been deployed, rather than inferring it from behavior.
    ``memory`` is added only for the operator (app/operator_token.py).
    """
    corpus = library.corpus(library.default)
    report: dict[str, Any] = {
        "status": "ok",
        "words": len(corpus),
        "units": len(corpus.units),
        "source": corpus.source,
        "license": corpus.license,
        "books": [book.id for book in library.books()],
        "loadedBooks": [book.id for book in library.books() if library.is_loaded(book.id)],
        "commit": os.environ.get("RENDER_GIT_COMMIT", "dev")[:7],
    }
    if presents_operator_token(authorization, operator_token):
        report["memory"] = current_memory()
    return report


@app.get("/api/health/memory")
def health_memory(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Process memory against its limits, which books are loaded, and cache counters.

    Unlike ``/api/health`` this loads nothing, so it is safe to poll on a small container.
    Served only to the operator (app/operator_token.py); anyone else gets a 404.
    """
    if not presents_operator_token(authorization, operator_token):
        raise HTTPException(status_code=404)
    return memory_report(memory_guard, library)


@app.get("/api/books/{book}/dataset")
def book_dataset_endpoint(book: str) -> FileResponse:
    """A searchable book's file as stored, for a visitor who saves it to search with no network."""
    try:
        found = library.book(book)
    except UnknownBookError:
        found = None
    if found is None:
        raise HTTPException(status_code=400, detail=error("unknown_book", "הספר המבוקש אינו קיים"))
    return FileResponse(found.data_path, media_type="application/gzip")


@app.get("/api/books")
def books_endpoint() -> dict[str, Any]:
    """The enabled books and what each one is, without loading any of them."""
    books = []
    for book in library.books():
        header = library.header(book.id)
        books.append(
            {
                "id": book.id,
                "he": book.he,
                "en": book.en,
                "group": {
                    "id": book.group,
                    "he": GROUPS[book.group][0],
                    "en": GROUPS[book.group][1],
                },
                "citationScheme": header["citationScheme"],
                "units": header["unitCount"],
                "source": header["source"],
                "textSource": header["textSource"],
                "license": header["license"],
                "otherLicenses": header.get("otherLicenses", []),
                "loaded": library.is_loaded(book.id),
                "hasEnglish": english_index.available(book.id),
            }
        )
    return {"default": library.default, "books": books}


@app.get("/api/units")
def units_endpoint(
    book: str = Query(DEFAULT_BOOK, description="Book id; see /api/books"),
) -> dict[str, Any]:
    """A book's unit list, grouped by work, for the UI's filter picker."""
    corpus = corpus_for(book)
    return {
        "units": [
            {
                "he": t.he,
                "en": t.en,
                "workHe": t.work_he,
                "workEn": t.work_en,
                "words": len(t),
            }
            for t in corpus.units
        ]
    }


def group_json(group: str) -> dict[str, str]:
    he, en = GROUPS[group]
    return {"id": group, "he": he, "en": en}


@app.get("/api/library")
def library_endpoint() -> dict[str, Any]:
    """Every readable book, in catalog order, and whether it can also be searched."""
    searchable = {book.id for book in library.books()}
    return {
        "books": [
            {
                "id": book.id,
                "he": book.he,
                "en": book.en,
                "group": group_json(book.group),
                "period": book.period,
                "units": len(book.units),
                "license": book.license,
                "otherLicenses": list(book.other_licenses),
                "textSource": book.text_source,
                "source": book.source,
                "searchable": book.id in searchable,
            }
            for book in read_store.books()
        ]
    }


@app.get("/api/read/units")
def read_units_endpoint(
    book: str = Query(..., description="Book id; see /api/library"),
) -> dict[str, Any]:
    """A readable book's units and the pages each has, for the reader's pickers."""
    try:
        info = read_store.book(book)
    except UnknownReadBookError:
        raise HTTPException(
            status_code=400, detail=error("unknown_book", "הספר המבוקש אינו קיים")
        ) from None
    return {
        "units": [
            {
                "he": unit.he,
                "en": unit.en,
                "workHe": unit.work_he,
                "workEn": unit.work_en,
                "pageKind": unit.page_kind,
                "pages": list(unit.pages),
            }
            for unit in info.units
        ]
    }


@app.get("/api/read")
def read_endpoint(
    book: str = Query(..., description="Book id; see /api/library"),
    unit: str = Query(..., description="The unit, by Hebrew name; see /api/read/units"),
    page: int = Query(..., ge=1, le=65535, description="Chapter, or block of an introduction"),
) -> dict[str, Any]:
    """One page of a book, with its citation and the pages on either side."""
    try:
        index = read_store.unit_index(book, unit)
        content = read_store.page(book, index, page)
    except UnknownReadBookError:
        raise HTTPException(
            status_code=400, detail=error("unknown_book", "הספר המבוקש אינו קיים")
        ) from None
    except UnitNotFoundError:
        raise HTTPException(
            status_code=400, detail=error("unknown_unit", "החלק המבוקש אינו קיים")
        ) from None
    except PageNotFoundError:
        raise HTTPException(
            status_code=400, detail=error("page_not_found", "אין טקסט בפרק המבוקש")
        ) from None
    info = read_store.book(book)
    commentaries = read_store.commentaries_for(book, info.units[index].en)
    return page_json(info, index, page, content, commentaries)


@app.get("/api/read/translation")
def read_translation_endpoint(
    book: str = Query(..., description="Book id; see /api/library"),
    unit: str = Query(..., description="The unit, by Hebrew name; see /api/read/units"),
    page: int = Query(..., ge=1, le=65535, description="Chapter, or block of an introduction"),
) -> dict[str, Any]:
    """The English translation of one page: its sections by ref, empty where there is none."""
    try:
        index = read_store.unit_index(book, unit)
    except UnknownReadBookError:
        raise HTTPException(
            status_code=400, detail=error("unknown_book", "הספר המבוקש אינו קיים")
        ) from None
    except UnitNotFoundError:
        raise HTTPException(
            status_code=400, detail=error("unknown_unit", "החלק המבוקש אינו קיים")
        ) from None
    found = translation_store.page(book, index, page)
    if found is None:
        return {"license": None, "sections": []}
    return {
        "license": found.license,
        "sections": [{"ref": list(ref), "text": text} for ref, text in found.sections.items()],
    }


@app.get("/api/read/search")
def read_search_endpoint(
    book: str = Query(..., description="Book id; see /api/library"),
    q: str = Query(..., description="A word, or a phrase"),
    unit: str | None = Query(None, description="Search only this unit (Hebrew name)"),
    limit: int = Query(READ_DEFAULT_LIMIT, ge=1, le=READ_MAX_LIMIT),
    offset: int = Query(
        0, ge=0, le=READ_MAX_OFFSET, description="Matches to skip, for 'show more'"
    ),
) -> dict[str, Any]:
    """Search inside one readable book, by scanning its pages."""
    try:
        query = SearchQuery.parse(q)
    except ValueError:
        raise HTTPException(
            status_code=400, detail=error("invalid_query", "יש להזין טקסט באותיות עבריות")
        ) from None
    try:
        info = read_store.book(book)
        unit_index = read_store.unit_index(book, unit) if unit else None
    except UnknownReadBookError:
        raise HTTPException(
            status_code=400, detail=error("unknown_book", "הספר המבוקש אינו קיים")
        ) from None
    except UnitNotFoundError:
        raise HTTPException(
            status_code=400, detail=error("unknown_unit", "החלק המבוקש אינו קיים")
        ) from None
    hits, more = search_book(
        read_store, book, query, unit_index=unit_index, limit=limit, offset=offset
    )
    return {"query": query.raw, "results": [hit_json(info, hit) for hit in hits], "more": more}


@app.get("/api/read/commentary")
def read_commentary_endpoint(
    book: str = Query(..., description="The book that is commented on; see /api/library"),
    unit: str = Query(..., description="The unit, by Hebrew name"),
    page: int = Query(..., ge=1, le=65535, description="The page of that unit"),
    commentary: str = Query(..., description="A commentary's id, from /api/read"),
) -> dict[str, Any]:
    """A commentary's comments on one page, under the sections they are on."""
    try:
        index = read_store.unit_index(book, unit)
        base = read_store.page(book, index, page)
        info = read_store.book(book)
    except UnknownReadBookError:
        raise HTTPException(
            status_code=400, detail=error("unknown_book", "הספר המבוקש אינו קיים")
        ) from None
    except UnitNotFoundError:
        raise HTTPException(
            status_code=400, detail=error("unknown_unit", "החלק המבוקש אינו קיים")
        ) from None
    except PageNotFoundError:
        raise HTTPException(
            status_code=400, detail=error("page_not_found", "אין טקסט בפרק המבוקש")
        ) from None
    chosen = [
        (found, unit_index)
        for found, unit_index in read_store.commentaries_for(book, info.units[index].en)
        if found.id == commentary
    ]
    if not chosen:
        raise HTTPException(
            status_code=400, detail=error("unknown_commentary", "הפרשנות המבוקשת אינה קיימת")
        )
    found, unit_index = chosen[0]
    try:
        comments = read_store.page(found.id, unit_index, page)
    except PageNotFoundError:
        comments = None  # the commentary does not reach this chapter: nothing to show
    by_section, unaligned = align_commentary(base, comments, found.id)
    return {
        "commentary": {
            "id": found.id,
            "he": found.he,
            "en": found.en,
            "unit": found.units[unit_index].he,
            "license": found.units[unit_index].page_licenses.get(page)
            or found.units[unit_index].license
            or found.license,
            "textSource": found.text_source,
        },
        "page": page,
        "bySection": {str(number): items for number, items in by_section.items()},
        "unaligned": unaligned,
    }


def portion_json(portion: Portion) -> dict[str, Any]:
    return {
        "labelHe": portion.label_he,
        "labelEn": portion.label_en,
        "book": portion.book,
        "unit": portion.unit,
        "page": portion.page,
        "available": portion.available,
        "sefariaUrl": portion.sefaria_url,
    }


@app.get("/api/daily/cycles")
def daily_cycles_endpoint() -> dict[str, Any]:
    """The daily-study cycles, and the dates each has readings for."""
    return {
        "cycles": [
            {
                "id": cycle.id,
                "he": cycle.he,
                "en": cycle.en,
                "books": list(cycle.books),
                "firstDay": daily_study.first_day.isoformat(),
                "lastDay": daily_study.last_reading_day(cycle.id).isoformat(),
            }
            for cycle in daily_study.cycles()
        ]
    }


@app.get("/api/daily/month")
def daily_month_endpoint(
    cycle: str = Query(..., description="Cycle id; see /api/daily/cycles"),
    month: str = Query(..., description="The month, as YYYY-MM"),
) -> dict[str, Any]:
    """A month of a cycle: each day that has a reading, with a short label for a calendar."""
    try:
        first = date.fromisoformat(f"{month}-01")
    except ValueError:
        raise HTTPException(
            status_code=422, detail=error("invalid_month", "החודש חייב להיות בצורה YYYY-MM")
        ) from None
    try:
        days = daily_study.month(cycle, first.year, first.month)
    except UnknownCycleError:
        raise HTTPException(
            status_code=400, detail=error("unknown_cycle", "הלוח המבוקש אינו קיים")
        ) from None
    return {
        "cycle": cycle,
        "month": month,
        "days": [
            {
                "date": day.isoformat(),
                "labelHe": portions[0].label_he,
                "labelEn": portions[0].label_en,
            }
            for day, portions in days
            if portions
        ],
    }


@app.get("/api/daily")
def daily_endpoint(
    cycle: str = Query(..., description="Cycle id; see /api/daily/cycles"),
    day: str = Query(..., alias="date", description="The date, as YYYY-MM-DD"),
) -> dict[str, Any]:
    """What a cycle reaches on a date, as pages the reader can open."""
    try:
        when = date.fromisoformat(day)
    except ValueError:
        raise HTTPException(
            status_code=422, detail=error("invalid_date", "התאריך חייב להיות בצורה YYYY-MM-DD")
        ) from None
    try:
        portions = daily_study.day(cycle, when)
    except UnknownCycleError:
        raise HTTPException(
            status_code=400, detail=error("unknown_cycle", "הלוח המבוקש אינו קיים")
        ) from None
    except NoReadingError:
        raise HTTPException(
            status_code=400, detail=error("no_reading", "אין קריאה בלוח הזה בתאריך זה")
        ) from None
    return {
        "cycle": cycle,
        "date": when.isoformat(),
        "portions": [portion_json(portion) for portion in portions],
    }


def english_search(
    raw: str, book: str, unit: str | None, before: int, after: int, limit: int, offset: int
) -> dict[str, Any]:
    """A search in the English of a book; a book without a translation finds nothing."""
    parts = split_terms(raw)
    if not all(query_words(part) for part in parts):
        raise HTTPException(
            status_code=400, detail=error("invalid_query", "Enter words in English letters")
        )
    corpus = corpus_for(book)
    before = max(MIN_CONTEXT, min(before, MAX_CONTEXT))
    after = max(MIN_CONTEXT, min(after, MAX_CONTEXT))
    limit = max(1, min(limit, MAX_LIMIT))
    offset = max(0, offset)
    if not english_index.available(corpus.book):
        return {"before": before, "after": after, "groups": [empty_group(p) for p in parts]}
    try:
        info = read_store.book(corpus.book)
        unit_filter = read_store.unit_index(corpus.book, unit) if unit else None
        groups = [
            english_group(
                english_index,
                corpus,
                lambda index: info.units[index].he,
                part,
                unit_filter,
                before,
                after,
                limit,
                offset,
            )
            for part in parts
        ]
    except (UnknownReadBookError, UnitNotFoundError):
        return {"before": before, "after": after, "groups": [empty_group(p) for p in parts]}
    except EnglishSearchError:
        raise HTTPException(
            status_code=503,
            detail=error("english_search_unavailable", "חיפוש באנגלית אינו זמין כעת"),
        ) from None
    return {"before": before, "after": after, "groups": groups}


@app.get("/api/search")
def search_endpoint(
    q: str = Query(..., description="One term, or several separated by a comma"),
    before: int = Query(
        DEFAULT_CONTEXT,
        description="Words of context before the match; clamped to the allowed range",
    ),
    after: int = Query(
        DEFAULT_CONTEXT,
        description="Words of context after the match; clamped to the allowed range",
    ),
    limit: int = Query(
        DEFAULT_LIMIT, description="Max results per group; clamped to the allowed range"
    ),
    unit: str | None = Query(None, description="Restrict to one unit (Hebrew name)"),
    book: str = Query(DEFAULT_BOOK, description="Book id to search; see /api/books"),
    offset: int = Query(
        0,
        description=(
            "Skip this many matches per group, for a group's own 'show more'; clamped to >= 0"
        ),
    ),
    lang: Literal["he", "en"] = Query(
        "he", description="'en' searches the English translation of the book instead"
    ),
) -> dict[str, Any]:
    if lang == "en":
        return english_search(q, book, unit, before, after, limit, offset)
    corpus = corpus_for(book)
    queries = parse_queries(q)
    return search(
        corpus,
        queries,
        before=before,
        after=after,
        limit=limit,
        unit_filter=unit,
        offset=offset,
    )


@app.get("/api/search/all")
def search_all_endpoint(
    q: str = Query(..., description="A word, or a phrase"),
    per_book: int = Query(3, ge=1, le=10, description="Matches shown for each book"),
) -> dict[str, Any]:
    """Search every enabled book that is loaded, and start loading the others.

    Loading a book takes seconds to a minute, so a request never waits for one: ``pending``
    counts the books not searched yet, and asking again finds them as they load. ``failed``
    names the books that could not be loaded or whose hits cannot be opened in the reader.
    """
    try:
        query = SearchQuery.parse(q)
    except ValueError:
        raise HTTPException(
            status_code=400, detail=error("invalid_query", "יש להזין טקסט באותיות עבריות")
        ) from None
    books = library.books()
    failed = library.failed()
    loaded = [book for book in books if library.is_loaded(book.id)]
    if len(loaded) + len(failed) < len(books):
        library.load_in_background()
    found = []
    for book in loaded:
        group = search_one(
            library.corpus(book.id), query, DEFAULT_CONTEXT, DEFAULT_CONTEXT, per_book
        )
        if not group["total"]:
            continue
        try:
            results = [_all_books_hit(book.id, hit) for hit in group["results"]]
        except LookupError:  # no reading archive, or a unit the reader does not have
            logger.exception("hits of book %s cannot be placed in the reader", book.id)
            failed = [*failed, book.id]
            continue
        found.append((book, group["total"], results))
    found.sort(key=lambda entry: -entry[1])
    return {
        "query": query.raw,
        "searched": len(loaded),
        "pending": len(books) - len(loaded) - len(library.failed()),
        "failed": failed,
        "books": [
            {
                "id": book.id,
                "he": book.he,
                "en": book.en,
                "group": book.group,
                "total": total,
                "results": results,
            }
            for book, total, results in found
        ],
    }


def _all_books_hit(book_id: str, hit: dict[str, Any]) -> dict[str, Any]:
    """A match of the corpus search, with the page of the reader it is on.

    Raises:
        LookupError: If the book has no reading archive or the archive lacks the hit's unit.
    """
    units = read_store.book(book_id).units
    unit = next((candidate for candidate in units if candidate.he == hit["unit"]["he"]), None)
    if unit is None:
        raise LookupError(f"{book_id}: no unit {hit['unit']['he']!r} in the reading archive")
    return {
        "unit": hit["unit"],
        "page": page_of(unit, hit["ref"]),
        "ref": hit["ref"],
        "citation": hit["citation"],
        "before": hit["before"],
        "match": hit["match"],
        "after": hit["after"],
    }


@app.get("/api/proximity")
def proximity_endpoint(
    a: str = Query(..., description="First word"),
    b: str = Query(..., description="Second word"),
    within: int = Query(6, ge=1, le=50, description="Maximum distance in words"),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    book: str = Query(DEFAULT_BOOK, description="Book id to search; see /api/books"),
) -> dict[str, Any]:
    """Bonus: find A and B occurring within `within` words of each other."""
    corpus = corpus_for(book)
    try:
        word_a = SearchQuery.parse(a).words_norm[0]
        word_b = SearchQuery.parse(b).words_norm[0]
    except (ValueError, IndexError):
        raise HTTPException(
            status_code=400, detail=error("invalid_query", "יש להזין שתי מילים באותיות עבריות")
        ) from None

    total, shown = find_proximity(corpus, word_a, word_b, within, limit)
    results = []
    for pair in shown:
        tr = pair["unit"]
        lo, hi = sorted((pair["posA"], pair["posB"]))
        results.append(
            {
                "text": " ".join(tr.tokens_raw[lo : hi + 1]),
                "unit": {"he": tr.he, "en": tr.en},
                "citation": tr.citation(lo),
                "sefariaUrl": tr.sefaria_url(lo),
            }
        )
    return {"total": total, "results": results}


class AnalyzeResultItem(BaseModel):
    """The subset of a search result the analysis prompt actually needs."""

    model_config = ConfigDict(str_max_length=2000)

    citation: str = ""
    before: str = ""
    match: str = ""
    after: str = ""


class AnalyzeGroup(BaseModel):
    model_config = ConfigDict(str_max_length=2000)

    query: str
    results: list[AnalyzeResultItem] = Field(default_factory=list, max_length=ai.MAX_TICKED_RESULTS)


class ChatTurn(BaseModel):
    """One prior turn of a follow-up conversation about an analysis answer.

    Sent back by the client on every follow-up question -- there is no
    server-side session, so the whole exchange since the initial answer
    (see ``AnalyzeBody.history``) rides along with each request, the same
    way the groups do. Never persisted past the request.
    """

    model_config = ConfigDict(str_max_length=2000)

    role: Literal["user", "assistant"]
    content: str


class AnalyzeBody(BaseModel):
    """One analysis turn: the search groups, the UI locale, and any follow-up history.

    Unknown fields are rejected, not ignored: an older client sent visitors'
    API keys in this body, and one still doing so must fail loudly rather
    than have the server accept them. Keys are used only by the browser now
    (see ``analyze_prompt_endpoint``).
    """

    model_config = ConfigDict(extra="forbid")

    # Same cap as a search's own comma-separated term limit (MAX_QUERIES) --
    # an analysis can never legitimately cover more groups than one search
    # response can contain.
    groups: list[AnalyzeGroup] = Field(min_length=1, max_length=MAX_QUERIES)
    locale: str = "he"
    # Empty on the first analysis of a set of groups; a follow-up question
    # in the "continue chatting" dialog resends everything said since (see
    # ChatTurn) so the model sees a coherent conversation, since nothing is
    # kept server-side between requests.
    history: list[ChatTurn] = Field(default_factory=list, max_length=ai.MAX_HISTORY_TURNS)


@app.post("/api/analyze/prompt")
def analyze_prompt_endpoint(body: AnalyzeBody) -> dict[str, Any]:
    """The exact prompt for an analysis, for the browser to send with the visitor's own key.

    No model call and no key: the browser calls the vendor directly (see
    app/ai.py's module docstring), so a visitor's key -- and the model's
    answer -- never reach this server.
    """
    prompt = ai.build_prompt(
        [g.model_dump() for g in body.groups],
        body.locale,
        [turn.model_dump() for turn in body.history],
    )
    return {"system": prompt.system, "messages": prompt.messages}


FEEDBACK_REPOSITORY = "joka-7/helech-va-ruach"
# A few reports at once, then one a minute: enough for a person, little for a script.
feedback_limiter = RateLimiter(RateLimitConfig(per_minute=1, burst=3), time.monotonic)
# All visitors' reports together, whatever addresses a script forges: at most ten at once,
# then one a minute, so the repository cannot be flooded with issues.
feedback_total_limiter = RateLimiter(RateLimitConfig(per_minute=1, burst=10), time.monotonic)


@app.post("/api/feedback", status_code=201)
async def feedback_endpoint(report: FeedbackReport, request: Request) -> dict[str, bool]:
    """File a visitor's feedback as an issue in the app's repository."""
    if report.website:  # only a bot fills the hidden field: answer as if it had worked
        return {"ok": True}
    peer = request.client.host if request.client else None
    wait = feedback_limiter.retry_after(
        client_address(request.headers.get("x-forwarded-for"), peer)
    )
    if wait == 0:
        wait = feedback_total_limiter.retry_after("all")
    if wait > 0:
        raise HTTPException(
            status_code=429,
            headers={"Retry-After": retry_after_header(wait)},
            detail=error("rate_limited", "Too many reports; try again shortly."),
        )
    config = FeedbackConfig.from_environ(os.environ, FEEDBACK_REPOSITORY)
    try:
        await file_feedback(report, config)
    except FeedbackNotConfiguredError:
        raise HTTPException(
            status_code=501, detail=error("feedback_unavailable", "Feedback is not set up here.")
        ) from None
    except FeedbackDeliveryError:
        raise HTTPException(
            status_code=500, detail=error("feedback_failed", "The report could not be sent.")
        ) from None
    return {"ok": True}


# Errors from visitors' browsers (static/telemetry.js). A few at once from one visitor, and all
# visitors' together are bounded too, so a script cannot fill the log.
client_error_limiter = RateLimiter(RateLimitConfig(per_minute=5, burst=10), time.monotonic)
client_error_total_limiter = RateLimiter(RateLimitConfig(per_minute=60, burst=120), time.monotonic)


@app.post("/api/client-error", status_code=204)
async def client_error_endpoint(report: ClientErrorReport, request: Request) -> Response:
    """Write an error that a visitor's browser reported to the server log."""
    peer = request.client.host if request.client else None
    wait = client_error_limiter.retry_after(
        client_address(request.headers.get("x-forwarded-for"), peer)
    )
    if wait == 0:
        wait = client_error_total_limiter.retry_after("all")
    if wait > 0:
        raise HTTPException(
            status_code=429,
            headers={"Retry-After": retry_after_header(wait)},
            detail=error("rate_limited", "Too many error reports; try again shortly."),
        )
    log_client_error(report, request.headers.get("user-agent"))
    return Response(status_code=204)


@app.exception_handler(MemoryPressureError)
def memory_pressure_handler(request: Request, exc: MemoryPressureError) -> JSONResponse:
    """Refuse the one request whose data cannot fit, rather than let the container be killed."""
    return JSONResponse(
        status_code=503,
        headers={"Retry-After": "30"},
        content={"error": "The server is short of memory; try again shortly.", "code": "memory"},
    )


class ChatPage(BaseModel):
    """The page the visitor has open, as plain text, to ground a free chat in."""

    model_config = ConfigDict(extra="forbid")

    citation: str = Field(max_length=200)
    text: str = Field(max_length=20000)


class ChatBody(BaseModel):
    """One free-chat turn: the exchange so far (ending with the new question) and the open page.

    Unknown fields are rejected for the same reason as in ``AnalyzeBody``: a client must never be
    able to hand this server a key.
    """

    model_config = ConfigDict(extra="forbid")

    locale: str = "he"
    page: ChatPage | None = None
    selection: str = Field(default="", max_length=4000)
    history: list[ChatTurn] = Field(min_length=1, max_length=ai.MAX_HISTORY_TURNS)


@app.post("/api/chat/prompt")
def chat_prompt_endpoint(body: ChatBody) -> dict[str, Any]:
    """The exact prompt for a free chat, for the browser to send with the visitor's own key.

    Like ``/api/analyze/prompt``: no model call and no key on this side.
    """
    prompt = ai.build_chat_prompt(
        body.page.model_dump() if body.page else None,
        body.selection,
        body.locale,
        [turn.model_dump() for turn in body.history],
    )
    return {"system": prompt.system, "messages": prompt.messages}


@app.exception_handler(HTTPException)
def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail
    if isinstance(detail, dict):
        content = {"error": detail.get("message", ""), "code": detail.get("code")}
    else:
        content = {"error": detail, "code": None}
    return JSONResponse(status_code=exc.status_code, content=content)


def _known_location(error: Any) -> tuple[object, ...]:
    """Where a validation error is, without the key name a client made up for an unknown field."""
    location: tuple[object, ...] = tuple(error["loc"])
    return location[:-1] if error["type"] == "extra_forbidden" else location


@app.exception_handler(RequestValidationError)
def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Return FastAPI's own 422s in the ``{error, code}`` shape every other error uses.

    ``code`` is null, as for any error without a stable code, so the page shows its generic
    message; ``error`` names each invalid field for a direct API caller. The submitted values
    are left out: they are the caller's input, not ours to echo.
    """
    problems = "; ".join(
        f"{'.'.join(str(part) for part in _known_location(error))}: {error['msg']}"
        for error in exc.errors()
    )
    return JSONResponse(
        status_code=422, content={"error": f"Invalid request: {problems}", "code": None}
    )


# Mounted last so that /api/* routes win; html=True serves index.html at "/".
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
