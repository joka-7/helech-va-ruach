# Low-level design — הלך ורוח (Helech va-Ruach)

Module contracts, the dataset schema, the error contract and the test plan.
Context is in [`HLD.md`](HLD.md).

## Dataset schema (`data/<book>.json.gz`)

Written by `scripts/build_dataset.py: write_dataset`; header fields first.

```jsonc
{
  "book": "mesillat-yesharim",
  "citationScheme": "chapter",          // how the book's largest unit is cited
  "source": "https://github.com/Sefaria/Sefaria-Export",
  "textSource": "Sefaria's Hebrew edition",
  "license": "Public Domain",
  "otherLicenses": [],                  // licenses some units carry instead
  "unitCount": 2,
  "wordCount": 31879,
  "units": [
    {
      "he": "מסילת ישרים, הקדמה", "en": "Mesillat Yesharim, Introduction",
      "sefariaTitle": "Mesillat Yesharim, Introduction",
      "work": "Mesillat Yesharim", "workHe": "מסילת ישרים",
      "version": "…",                     // the Sefaria version this unit came from
      "alsoFrom": ["…"],                  // other versions that filled in its missing pages
      "pageLicenses": {"12": "CC-BY-SA"}, // pages under a license other than the unit's
      "citationScheme": "section",        // per unit; falls back to the book's
      "sections": [ { "ref": [43], "segments": ["…"] } ]
    }
  ]
}
```

A unit also carries `license` when it differs from the book's (`otherLicenses` in
the header lists those, and `/api/books` passes it on).

## `app/hebrew.py` — normalization primitives

- `tokenize(text) -> list[(raw, normalized)]`: runs of Hebrew letters and
  their niqqud, in reading order. `raw` keeps niqqud and any abbreviation
  mark; `normalized` drops niqqud and geresh/gershayim and folds final
  letters. A maqaf or any other non-letter splits words.
- `words(text)`: the normalized words of a query, by the same rule.
- `pointed_form(raw)`, `has_marks(text)`: a word's niqqud in canonical (NFC) order with finals folded, for comparing pointed words; whether a text has any mark.
- Geresh (`׳`, `'`, `’`) and gershayim (`״`, `"`) between letters stay inside
  the word, and a trailing geresh belongs to it; a trailing double quote does
  not (`WORD_RUN`).
- `he_number(n)`: Hebrew numerals, avoiding the divine name (15, 16).
- `normalize_finals`, `strip_marks`, `has_hebrew`.

## `app/citation.py` — locations and how they are cited

A `Ref` is a tuple of 1 to 4 integers, packed 16 bits each into one `int`
(`pack_ref`, `unpack_ref`). A scheme (`CitationScheme` protocol) turns a ref
into the Hebrew citation, the English citation, the Sefaria URL and result
fields.

| Scheme | Arity | Hebrew citation | Sefaria URL |
| --- | --- | --- | --- |
| `section` | 1 | `<unit> מ״ג` | `<Title>.43` |
| `chapter` | 2 | `<unit> ה:י` | `<Title>.5.10` |
| `chapter-segment` | 3 | `<unit> ה:י` | `<Title>.5.10.1` |

Spaces in a title become underscores in the URL. On 2026-11-29 the first link
of each of the 113 units resolved on Sefaria's API (`/api/texts/<ref>`) with
Hebrew text; later references in a unit follow the same scheme and were not
checked one by one.

## `app/books.py` — which books exist, and which are loaded

`KNOWN_BOOKS` lists `Book(id, he, en, data_file, group)`; `GROUPS` maps a group
id to its Hebrew and English names. `BookLibrary.from_environ` reads
`ENABLED_BOOKS` and validates it at startup (`BookConfigError`: empty set,
duplicate, default not enabled, data file missing). `corpus(book_id)` loads on
first use with one lock per book so two simultaneous first requests read the
file once. `header(book_id)` describes a book without loading it.

Errors: `BookError` ← `UnknownBookError`, `BookConfigError`.

## `app/corpus.py` — model and indexes

- `Segment(text, start, end)`: one paragraph and its token range.
- `WordIndex`: three flat arrays (sorted distinct words, shared positions,
  offsets). `get(word)` is a binary search; `suffix_matches(suffix)` scans the
  distinct words for those ending with it.
- `Unit`: one unit's token stream (interned strings), segments, packed refs and
  index. `add_segment(ref, text)` rejects a ref out of order; `segments_under`,
  `ref_at`, `citation`, `citation_en`, `sefaria_url`, `ref_fields`.
- `Corpus(dataset)`: builds a `Unit` per entry, using the entry's scheme or the
  book's. `unit_by_name`, `unit_by_en`.
- `load_corpus(path)`: reads and indexes one file, uncached (the library owns
  caching).

## `app/search.py` — matching, proximity, KWIC

`Query.parse` turns text into normalized words (`words_norm`) and, per word, the niqqud the user typed (`pointed`, `None` for an unpointed word). The `find_*` functions and `read_search.find_in_text` take that `pointed` tuple and keep a candidate only if each pointed word equals the printed word's `pointed_form` (the first word of a prefix match: ends with it); a printed word with no niqqud agrees with any. `find_exact_word`,
`find_with_prefix`, `find_phrase`, `find_phrase_with_prefix` return `Match`
objects; `find_proximity` counts the pairs within N tokens in one unit and returns the first `limit` of them, finding each word's partners by binary search. `search`
runs a list of queries and shapes each match as KWIC with the full paragraph,
citation and link. Exact matches sort before prefix matches; `before`/`after`
are clamped to 1–50, `limit` to at most 200, `offset` to at least 0.

## `app/process_memory.py` — the process's memory

`parse_status(text)` reads `VmRSS` and `VmHWM` (kB) from the text of
`/proc/<pid>/status` and returns `{"residentMb", "peakMb"}`, or `None` if either is
missing or malformed. `current_memory(path)` reads `/proc/self/status` and returns
`None` where it does not exist. `/api/health` reports it to the operator (with
`HEALTH_TOKEN`), so the figure can be read from a script without the Render dashboard.

## `app/lru.py`, `app/memory_guard.py`, `app/health.py` — bounded memory

`BoundedLRU(max_entries, pinned)` is a thread-safe LRU: `get` (marks recent), `peek`, `put`
(returns the value held), `evict_oldest` (skips pinned keys), `keys`, `stats` (entries, hits,
misses, evictions). `MemoryGuard` reads RSS (`/proc/self/statm`); `ensure_headroom` and
`loading(expected_mb)` make room by calling the registered evictors (`BookLibrary.evict_oldest`)
and `malloc_trim` until the load fits the soft limit, count loads in flight as reserved memory,
wait up to `MEMORY_WAIT_SECONDS` for room, and raise `MemoryPressureError` past the hard limit;
`main.py` turns it into a 503 with `code: "memory"`. `BookLibrary.corpus` loads under
`guard.loading(book.expected_mb)`. `memory_report` (`GET /api/health/memory`, operator only: `app/operator_token.py`) gives RSS, limits,
`forcedEvictions`, `refusedLoads`, `loadedBooks` and the cache counters, and loads nothing.
Config keys: `MEMORY_SOFT_LIMIT_MB`, `MEMORY_HARD_LIMIT_MB`, `MEMORY_WAIT_SECONDS`,
`MAX_CACHED_BOOKS` (see `.env.example`).

## `app/read_store.py` — the reading archives

One zip per book in `data/read/`, written by `scripts/build_dataset.py:
write_read_archive`: `header.json` (format 1: id, names, group, catalog `order`, source,
license, `otherLicenses`, word count, and per unit its names, `sefariaTitle`, scheme,
`pageKind`, `pages` and, where some pages came from a version under another license,
`pageLicenses`) and one member `<unit index>/<page>.json` =
`{"sections": [[ref, text], ...]}`. A page is a chapter (first part of the ref) for a
unit cited by chapter, and a block of 50 sections for a unit cited by one number
(`split_pages`).

A section row is `[ref, text]`, or `[ref, text, notes]` where the text marks comments of a
commentary on it (`notes` is `{commentary book id: [comment numbers]}`); `Page.notes` maps a
section's index in the page to them. A commentary's header also has `commentaryOn` (the id of the book it is on) and, per unit,
`commentsOn` (the English name of the unit it is on, or null). `ReadStore.commentaries_for(book,
unit_en)` lists the commentaries on a unit, from an index built at startup (names compared without
case), in catalog order.

`ReadStore(directory)` reads and checks every header at startup and raises
`ReadArchiveError` for a missing directory, a file that is not a zip, a bad or
other-format header, duplicate unit names, or a file named for another book.
`books()` lists them in catalog order; `unit_index(book, unit_he)` and
`page(book, unit_index, page)` read one page, decompressing only that member.

Errors: `ReadError` ← `ReadArchiveError`, `UnknownReadBookError`, `UnitNotFoundError`,
`PageNotFoundError`.

## `app/reader.py` — shaping a page

Pure functions over what the store returns. `page_json` builds the API answer: the
book and unit, the citation (Hebrew and English; a block page cites its range), the
Sefaria link (the chapter, or a block's first section), each section with its label as
Hebrew numerals, the license that applies (the page's own, else the unit's, else the book's), and `prev`
and `next`, and `commentaries` (the ones on this unit). `align_commentary(base, comments)` puts each
comment under a section of the base page, in one of two ways. Where `base.notes` has markers for
the commentary (the Mishnah Berurah on the Shulchan Arukh), a marker names the comment numbers
that hang on its section, and a comment is placed by its last ref number (the first marker wins; a
comment no marker names is returned apart). Otherwise a comment `(chapter, section, n)` goes under the
section with the same second number. Either way it is labelled with its number as a Hebrew
numeral. The Kaf HaChayim, whose comments run through a chapter, is renumbered `(chapter, seif, n)` at build time from the `[סעיף א']` tags at the start of its comments (`place_by_seif_tag`, catalog key `seifTags`). The Tur's commentaries have one section to a siman to go under, so they are renumbered `(chapter, 1, n)` (`place_whole_chapter`, catalog key `wholeChapter`). A work whose pinned versions each hold some of its parts (Likutei Halakhot, one volume to a version) is built with `lenient` schema parts; the build then fails unless every schema leaf came from some version or is named in the catalog key `missingParts`. A comment naming a section the page lacks, or numbered less deeply, is returned apart
with a label saying where it is on; no page gives nothing. `neighbour` finds them, crossing into the next or previous unit that has
pages, so reading continues through a book (Mishneh Torah across its hilchot); it is
`None` at either end.

## `app/daily.py` — daily study

`scripts/build_daily.mjs` writes `data/daily-hebcal.json.gz`: for each of nine
`@hebcal/learning` cycles, its answer for every date from `firstDay` to `lastDay`, as the
library gives it. `DailyStudy(store, path)` loads it and raises `DailyDataError` for a
missing or malformed file, a missing cycle, or a cycle's book not in the archives.
`day(cycle, date)` maps one reading to `Portion`s with a per-cycle mapper:

| Cycle | Reading from the library | Mapped to |
| --- | --- | --- |
| `rambam-1`, `rambam-3` | `{name, perek}` | `Mishneh Torah, <name>`, chapter `perek` (units compared without case); a `"1-21"` list opens the block holding item 1; `"1:1-4:8"` opens chapters 1 to 4 |
| `kitzur-shulchan-arukh` | `{b, e}`, `"30:4"` to `"31:1"` (`E` = end of siman) | simanim `b` to `e`; a bare number or `Klalim` is a note; a typo'd end falls back to the start |
| `arukh-hashulchan` | `{k, v}`, `"388.4-390.3"` | `Arukh HaShulchan, <k>`, simanim in range (only its two ends if the range is over 20) |
| `shemirat-halashon` | `{bk, k, b, e}` | the unit for the gate (`_SHEMIRAT_UNITS`), chapters `b` to `e` |
| `chafetz-chaim` | `{k, b, e}` | principle and paragraph of `9.5`; introductions, preface and illustrations by name |
| `sefer-hamitzvot` | `"N236, P186, Principle 1-3"` | each mitzvah's page; a non-mitzvah item is a note |
| `dirshu-daf-halacha` | `{b, e}` simanim | `Mishnah Berurah`, simanim `b` to `e` |
| `tanya-yomi` | `{book, chap, section?}` | the unit for `book` (`_TANYA_UNITS`), plus `section` for the title page, approbations, foreword and Chinukh Katan; chapter `chap`; a one-block section is its unit's name |

A `Portion` is `available` only if the unit has that page; otherwise it still carries a
Sefaria link. Numbers the library gives as text are read with `_whole`, which rejects
anything else. Errors: `DailyError` ← `DailyDataError`, `UnknownCycleError`,
`NoReadingError`. `SECTIONS_PER_BLOCK` in `read_store.py` must equal the builder's; a test
checks it.

## `app/ai.py` — the AI prompt

`build_prompt(groups, locale, history)` returns the system prompt and the
messages. Caps: 5 groups, per-group and per-result limits, snippet words, and
20 history turns, enforced here as well as in `main.py`. The system prompt is
framed for halakhic, mussar and Jewish-thought texts.

## `app/main.py` — HTTP boundary

Wiring: the library is built at import (a bad `ENABLED_BOOKS` stops startup);
`lifespan` loads the default book; CORS allowlist; a middleware sets
`Cache-Control: no-cache` on static assets; another sends `SECURITY_HEADERS` (a
Content-Security-Policy that allows scripts only from this origin and Google's sign-in
and forbids framing, plus `nosniff`, `Referrer-Policy` and `Permissions-Policy`) with every
response. `vercel.json` sends the same headers, and `tests/test_search.py` fails if the two
differ. `static/` is mounted at `/`.

**Rate limit.** The `limit_api_rate` middleware (`app/rate_limit.py`) gives each client
a token bucket: `RATE_LIMIT_BURST` requests at once (default 200), refilled at
`RATE_LIMIT_PER_MINUTE` (default 600; `0` turns the limit off), generous because a school
behind one address is one client. Past it, an `/api/` request
gets 429 with `Retry-After` and `{"error", "code": "rate_limited"}`; the page and its assets
are never limited. The client is the first and the last `X-Forwarded-For` entry together:
Vercel overwrites that header with the visitor's address and the proxies in front of Render
append theirs. A caller that reaches Render directly can forge the first entry but not the
last, so it gets a bucket of its own rather than using up the visitor's; if the last proxy's
address varies, a visitor gets several buckets, which loosens the limit and never wrongly
throttles. A caller that forges a new first entry on every request would get a new bucket each time, so a second bucket, ten times as large (`hop_limiter`, `RateLimitConfig.for_hops`), is kept per last entry alone and is checked only behind a proxy. At most 10,000 clients are tracked, least recently seen dropped first. The buckets live in the process, so
a restart or a second instance starts them afresh. A bad value stops startup.

**Body size.** `BodyLimitMiddleware` (`app/body_limit.py`) answers 413 with
`{"error", "code": "body_too_large"}` to a body over 256KB, by its `Content-Length` or, for a
chunked body, as soon as the bytes read pass the limit. Pydantic's own length caps run only
after the whole body is in memory, so they alone would not keep a huge request from
exhausting the container.

**Access log.** uvicorn logs the client's IP address and the full address of each request, and
a search's address holds the words searched. `hide_visitor_details` (`app/access_log.py`),
called in `lifespan`, drops both, so the log keeps the method, the path and the status.
`static/privacy.html` says so; change the two together.

| Route | Purpose |
| --- | --- |
| `GET /api/health` | status, default book's size, enabled and loaded books, commit; with `Authorization: Bearer <HEALTH_TOKEN>` also `memory` (`residentMb`, `peakMb`, or null off Linux) |
| `GET /api/books` | each book: names, group, scheme, unit count, source, license, loaded, `hasEnglish` |
| `GET /api/units?book=` | a searchable book's units with `workHe`, `workEn` and word counts |
| `GET /api/library` | every readable book: names, group, unit count, license, `otherLicenses`, source, `searchable` |
| `GET /api/search/all` | `q`, `per_book` (≤ 10): `books` (each with `id`, names, `group`, `total` and up to `per_book` `results` carrying `unit`, `page`, `ref`, `citation`, `before`, `match`, `after`), `searched`, `pending` and `failed` (books that could not be loaded, or whose hits the reader cannot open). Books not loaded yet are not waited for: `BookLibrary.load_in_background` loads them one after another, logs and records one that fails (`BookLibrary.failed`) without stopping the rest, and a later request finds them |
| `GET /api/read/search` | `book`, `q`, optional `unit` (Hebrew name), `limit` (≤ 100), `offset`: `results` (each with `unit`, `page`, `ref`, `label`, `citation`, `kind`, `before`, `match`, `after`) and `more`. `app/read_search.py` scans the book's pages (`ReadStore.scan`), the first word with an attached prefix as in `app/search.py`, and stops at the first match past the page asked for |
| `GET /api/read/units?book=` | a readable book's units with `pageKind` and `pages` |
| `GET /api/read/commentary` | `book`, `unit`, `page`, `commentary`: `bySection` (halacha number → comments), `unaligned`, and the commentary's license and source; a chapter it does not reach gives both empty |
| `GET /api/daily/cycles` | the nine cycles: id, names, books, first and last date with a reading |
| `GET /api/daily/month` | `cycle`, `month` (YYYY-MM): `days`, each `date`, `labelHe`, `labelEn` (the day's first portion); days without a reading are left out |
| `GET /api/daily` | `cycle`, `date` (YYYY-MM-DD): the day's portions as `labelHe`, `labelEn`, `book`, `unit`, `page`, `available`, `sefariaUrl` (null `book` for a note) |
| `GET /api/read` | `book`, `unit` (Hebrew name), `page`: one page as `page_json` shapes it |
| `GET /api/read/translation` | `book`, `unit`, `page`: `license` and `sections[]` of `ref` and `text`, the page's English from `data/read-en/<book>.zip` (`app/translation_store.py`); empty where the book has none; 400 `unknown_book` / `unknown_unit` |
| `GET /api/search` | `q`, `book`, `unit`, `before`, `after`, `limit`, `offset`, `lang` (`en` searches the book's English, `app/english_search.py`: results carry `lang: "en"`; 400 `invalid_query` for a query with no English words; 503 if the index cannot be built; a book without a translation finds nothing) |
| `GET /api/proximity` | `a`, `b`, `within`, `book` |
| `POST /api/analyze/prompt` | the AI prompt for the browser to send |
| `POST /api/chat/prompt` | the prompt for a free chat: the open page and any selected passage as background, `SEARCH:` lines for suggested searches (`ChatBody`; unknown fields → 422); no model call |
| `POST /api/feedback` | `{kind: bug\|idea\|question, message (5–2000 chars), contact?, website?}` (unknown fields → 422); files a GitHub issue through `app/feedback.py` and answers 201 `{ok}`; 501 `feedback_unavailable` with no token, 500 `feedback_failed`, 429 after 3 reports in a row (one a minute after); a filled `website` (the hidden field) is answered 201 and dropped |
| `POST /api/client-error` | `{kind: error\|rejection, message (≤2000 chars), source?, line?, column?, page?}` (unknown kind → 422); sent by `static/telemetry.js` for an uncaught browser error; writes one `client error (...)` warning to the log through `app/client_errors.py` (message cut to 300 chars, no query or hash) and answers 204; 429 past 10 reports at once from one visitor (5 a minute after), or 120 from all visitors together (60 a minute after) |

Error contract: HTTP 400 with `{"error": <Hebrew message>, "code": <stable>}`
for `empty`, `too_many`, `invalid_query`, `unknown_book`, `unknown_unit`, `page_not_found`, `unknown_cycle`, `no_reading`, `unknown_commentary`; 422 for a malformed body or `invalid_date`; for a malformed
analyze body. `http_exception_handler` is the single place that shapes it.

## Daily reminder — `dailyReminderIcs` and `googleReminderUrl` in `static/app.js`

A collapsed "Daily reminder" row below the calendar opens a card that is set up as in the Az Kavanu
app: up to six reminders, each with a time of day (hour and minutes typed or picked with the phone's clock, 24-hour) and its own days ("every day", or chosen weekdays) and, under "More options", a title, the first date, an end (never, a date, after a
number of times), the calendar alert (for the file) and details. It can then be used in these ways:

- **Open in Google Calendar**, the main button, is a link per reminder (`googleReminderUrl`) that opens Google
  Calendar's new-event screen with the same settings. Such a link cannot carry an alert, so Google Calendar
  uses the person's own default.
- **File for another calendar** downloads `daily-reminder.ics`: one repeating event per reminder (`RRULE`
  `FREQ=DAILY`, or `FREQ=WEEKLY;BYDAY=…` when days are chosen; `UNTIL` or `COUNT` when it ends), with
  an alarm as chosen and a link back to the app. The times have no time zone, so they follow the phone's.
- **Remind me in the app** shows only in the Android app (`window.SCHEDULES_REMINDERS`). A web page is stopped
  once it is closed or the phone sleeps, so it cannot remind.

The reminders are stored as `{items: [{time, days}]}` under `helech-va-ruach:reminder-time`. On the web that only fills
the card in on the next visit; in the Android app it is what reminds, so there only the button saves it.

In the Android app `mobile/src/native.js` hears the page's `reminder-changed` event and schedules the
saved times with Android (`notificationsFor` in `mobile/src/reminders.js`, one weekly notification per
time and weekday), so they fire with the app closed; alarms are inexact and can be a few minutes late.

## Times learned — `adjustDoneTimes` in `static/app.js`

Beside the reader's "learned" mark, a plus and a minus count how many times a page was
learned. The count is kept in `helech-va-ruach:done-times` (key → count, only for 2 or more), next
to the done mark in `helech-va-ruach:learned-pages`: a page that is marked and has no count was learned once.
The buttons show only while the page is marked; minus stops at one (the mark itself
removes it), and marking a page again starts from one. Nothing is sent to a server.

## `app/feedback.py` — feedback as a GitHub issue

`FeedbackReport` is the validated form; `FeedbackConfig.from_environ` reads
`FEEDBACK_GITHUB_TOKEN` (a token that can only create issues; unset = feedback off) and
`FEEDBACK_GITHUB_REPO` (default: this app's repository; several apps can share one private
repository, because each issue's title and body name the app, taken from the default repository's name). `file_feedback` posts the issue with
`urllib` in a thread and raises `FeedbackNotConfiguredError` or `FeedbackDeliveryError`;
`main.py` turns those into 503 and 502, and never returns the token or GitHub's answer. The
visitor's text goes inside a code fence (`issue_payload`), so links and `@mentions` in it do nothing.
The optional email is written into the issue (also fenced) only where `FEEDBACK_GITHUB_REPO` is set
explicitly, which must name a private repository; with the default (this app's public repository)
it is dropped. `feedback_limiter` in `main.py` is separate from the API-wide limit.

## Reader tools — AI icons and the passage card, in `static/app.js`

The "AI" button beside the note button (`#reader-ai-toggle`) puts a small AI icon on every paragraph of the open page (`addAiIcons`, class `ai-open` on the page); tapping one calls `openFreeChat(passage)` with that paragraph's text (`aiPassage`, without the note and AI icons and the commentaries inside it). The chat window shows the passage it was opened about as a card at the top (`chatQuoteCard`, with "show more" and "remove from the question"); what is removed is not sent. `chatSelection` remembers the last selection for 15 seconds (`SELECTION_MEMORY_MS`), because a tap on a button clears a phone's selection before the click arrives, and uses it once. The page information opens from the line under the title (`#reader-info`), not an icon.

## `static/drive-sync.js` — saved items to Google Drive

`DriveSync.create({clientId, prefix, store, validate, recents, onPulled, onRenewing})` returns `{configured, state, onStatus, preload, resume, renewOnGesture, connect, disconnect, changed, refreshIfStale, syncNow}`. `store` is `{listKept(), put(item), remove(id)}` over the saved-items IndexedDB; `validate(item)` rebuilds a downloaded item or throws. `onRenewing()` is called when a renewal or connect starts, and Google's sign-in window opens 2.5 s later (`NOTICE_MS`, inside the few seconds a browser allows after a tap), so the app can say why first. While the phase is `needsSignIn`, a strip at the top of the page (`#sync-renew`) says that a tap anywhere syncs again, and tapping the strip itself connects. A connected page loads Google's script at `resume()` even with a live token, and `armExpiry()` sets the phase to `needsSignIn` once the token is within `RENEW_AHEAD_MS` of expiring, so a page left open past the hour renews on the next tap without a reload.

- One Drive file per saved item in `appDataFolder`, named `item-<first 40 hex of SHA-256(id)>`; appProperties `sa` (the item's `savedAt`) and `del` (`"1"` for a tombstone, an empty file kept for 90 days).
- `reconcile(local, remote, ledger, now, deleted)` is pure: per item the newer `savedAt` wins; an item present only on Drive is pulled, and a tombstone is written only for an item the visitor deleted or unsaved here. The app tells `markDeleted(id)` (stored as `<prefix>:drive-deleted`, id → time, forgotten once Drive has been told) from `savedDelete`, the unsave buttons and the note box. An item that is merely missing here (the browser dropped this site's storage, a failed write) is never taken as a deletion: Drive's copy is brought back.
- The recent list travels as one small file per device, `recent-<16 hex>` (titles and places only, never page text, at most 120 entries, plus the ids the visitor hid and when). A device writes only its own file, so two devices cannot overwrite each other, but it reads its own file back too, and what it writes is the union of its entries and what the file already held (`mergeOwnRecents`), so a device whose storage was cleared gets its list back and never writes an empty one over it; `recents.receive({entries, hidden})` gets the union of the other devices' files (newest read time per id) and the app shows it beside its own recents, within the chosen limit, opening an entry from the server. `recents.own()` returns this device's `{entries, hidden}`; the file is rewritten only when its content changed (`<prefix>:drive-recent-sig`). A file untouched for 90 days is deleted. The device id is `<prefix>:drive-device`; the entries received are in `<prefix>:recent-remote` and the hidden ids in `<prefix>:recent-hidden`.
- A page's notes travel as one item each, `notes|<page key>` (`noteItemsForSync`, `putSyncedNotes`, `removeSyncedNotes` and `validSyncedNotes` in `static/app.js`), kept in `localStorage` under the notes key as before: the store adapter lists them beside the IndexedDB items, and the notes' `at` is the item's `savedAt`. Only the fields the notes use are taken from Drive.
- Apps that share a Google Cloud project share `appDataFolder`, so new files carry appProperties `app` (the `prefix`) and files marked with another app are ignored. Files from before the mark are read by all.
- Learned marks (`marks` option: the reader's done marks, their counts, the calendar's days, and the remembered and the chosen line of each book, `static/bookmarks.js`) travel as one file per device, `marks-<16 hex>`, holding every entry as `[when, value]`, a removed one with a `null` value; the newest of each entry wins (`noteMarks`, `syncMarks`). A store that is missing or unreadable removes nothing.
- Downloaded content is untrusted: `validate` failing leaves the item untouched and counts it in `state().skipped`.
- The access token lives in `localStorage` (`<prefix>:drive-token`) with its expiry, so a visit within its hour stays connected; it is never uploaded and opens only this app's hidden Drive folder. A browser offers no silent renewal, so `renewOnGesture()` (called from every tap, `static/app.js`) asks for a new token from that tap once the current one has under 5 minutes left; with the account's email remembered (`<prefix>:drive-account`, sent as `login_hint`) Google skips its chooser and the window closes by itself. If the visitor closes that window the app stops asking until they tap the cloud; the status then stays `needsSignIn`. Google's script loads on `preload()` (settings opened) or `resume()` (already connected).
- Errors are `SyncError` with `code` `auth`, `network` or `drive`; the status phase is `off`, `signedOut`, `syncing`, `synced`, `needsSignIn` or `error`.

## `scripts/build_dataset.py` — corpus build

`scripts/catalog.json` lists the books; `load_specs` turns each entry into a `BookSpec`
(`id`, `he`, `en`, `group`, `licensePreference`, `searchable`, and either `texts`
(Sefaria titles) or a table-of-contents `category` minus `skipCategories`; optionally
`license`, `textSource`, `versions` and `work`). Unknown or missing keys and duplicate
ids are errors. `versions` lists exact version titles per text, best first, for a text no
single version covers.

- `find_leaf` / `category_leaves` locate texts in Sefaria's table of contents; the latter
  also returns the category that holds each text (the group, for Mishneh Torah's sefarim).
- `pick_version` chooses among a text's versions by license preference, or validates an
  explicit one; no allowed license is an error.
- `version_file` names a version's file the way the export writes it (without `:` and `?`).
- `schema_units` walks the schema tree into leaves; `build_unit` picks the scheme by
  nesting depth (1 → `section`, 2 → `chapter`, 3 → `chapter-segment`), cleans each segment
  with `clean_segment` (markup, footnotes and entities removed) and drops a unit with no
  text. Numbering deeper than three levels is rejected.
- `build_text` builds one text's units from its chosen version(s); a unit comes from the
  first version that has it; where another version has the same unit, `fill_missing_pages` adds
  the pages the first lacks, each keeping its version's license in `pageLicenses`.
  `build_book` builds every text (8 threads), requires unique
  unit names, sets the book's license (the catalog's, else `main_license`: the one most
  words are under), keeps `license` only on units under another, fills `textSource` from
  the versions used when the catalog gives none, and writes `otherLicenses`.
- `extract_notes(raw, markers)` reads the comment numbers out of a segment's
  `<i data-commentator=... data-label=... | data-order=...>` markers (a few write the name without its
  opening quote; a label wins over a number where a marker has both), by commentary book, for the
  commentators the catalog gives a `marker`; `hebrew_label` turns the label (`"יב"`) into a number. `build_unit` keeps the result as the section's `notes`;
  `write_dataset` leaves them out of the search dataset. A catalog entry's `commentsOn` says which
  unit of a commentary is on which unit of the other book where the titles do not.
- `source_of` lists the versions used, each once, ignoring stray spaces. `comments_on` reads the
  unit a commentary unit is on from its title (the part after the first " on "); `build_book` sets
  `commentsOn` on every unit of a book whose catalog entry has `commentaryOn`.
- `split_pages` and `write_read_archive` write `data/read/<id>.zip` (see `read_store`).
  `main` builds the archive for every book and the search dataset for `searchable`
  ones; `--archive-from-dataset` writes only the archive from the committed dataset.

## Logging

Not designed yet: the only output is one startup line in `app/main.py`. A
structured logging plan is outstanding.

## Test plan

One test file per module under `tests/`, table-driven where a function has
many cases. Search and API tests run against the real committed datasets;
nothing else touches the network, the clock or random numbers. Mocks are used
only for the loader in `test_books.py` (the I/O boundary). The front end is
checked by hand in a browser.

## `static/device-search.mjs` — search on the device

`native.js` sets `window.DEVICE_ANSWER`; `apiFetch` asks it first. `device-answer.js` answers `/api/search` (Hebrew), `/api/books` and `/api/units` for the books in `DEVICE_BOOKS`, and returns `null` for everything else, which goes to the server. One book is held in memory at a time. A unit is kept as its paragraphs and one string of normalized words, so a word, an ending or a phrase is a substring search; results keep `app/search.py`'s order. The list files are written by `scripts/build_offline_api.py` from `ENABLED_BOOKS` in `render.yaml`; a book added there is added to `DEVICE_BOOKS` too.

The website uses the same engine for books the visitor saved (`static/saved-search.mjs`, settings, "search without internet"): the dataset is downloaded from `GET /api/books/{book}/dataset` into a cache of its own, with the book and unit lists. `apiFetch` asks it only when the server can't be reached.
