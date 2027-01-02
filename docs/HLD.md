# High-level design — הלך ורוח (Helech va-Ruach)

What the system is, why it is shaped this way, and how a request flows through
it. Per-module detail is in [`LLD.md`](LLD.md); the file-by-file map is in
[`STRUCTURE.md`](STRUCTURE.md).

## Requirements

**Functional.**

- Given a Hebrew word, name or phrase (up to 5, comma/semicolon-separated,
  OR'd together), find every occurrence in the selected book and return it as
  KWIC: a configurable window of words before and after, plus the full
  paragraph on demand.
- A query matches three ways: exact, with an attached Hebrew prefix on the
  matched word, and exact phrase (with the same prefix allowance on the
  phrase's first word only). A word typed with niqqud finds only that
  vocalization; a word the book prints without niqqud agrees with any.
- Every result carries a citation in the book's own numbering and a Sefaria
  deep link. A proximity search finds two words within N tokens.
- Books are grouped (הלכה, מוסר, מחשבת ישראל, חסידות) and may be split into units
  that can be filtered by name.
- Every book can be **read** a chapter at a time (256 books and 52 commentaries), with the chapter on
  either side one step away and the reading continuing into the next unit. Only
  thirty-one books are also searchable.
- Eight commentaries on the Mishneh Torah can be shown **under each halacha** of the page being
  read (Maggid Mishneh, Kessef Mishneh, Hasagot HaRa'avad, Lechem Mishneh, Migdal Oz, Mishneh
  LaMelech, Ohr Sameach, Kiryat Sefer), five commentaries on the Tur under each **siman**, and forty-one under each **seif of the Shulchan
  Arukh**, by part (Mishnah Berurah, Kaf HaChayim, Magen Avraham, Turei Zahav, Be'er HaGolah, Ba'er Hetev, Sha'arei
  Teshuvah, Ateret Zekenim, Chok Yaakov, Eshel Avraham, Biur Halacha, Beur HaGra). Each is a book
  of its own too.
- A reader can **search inside the book it has open** (any of the readable books, not only the thirty-one searchable ones): the server scans that book's pages from its archive, so no extra memory is held, and a result opens its page at the section.
- The reader's search box can search **every searchable book** at once (`/api/search/all`): the books that are loaded answer at once, and the rest load in the background, so a first search after a restart is partial and says how many books are pending. The first such search starts loading all the searchable books, so the process then holds them all (440 MB measured on Render).
- The reader lists a field's books **by the period they were written in** (גאונים, ראשונים, אחרונים, the 19th and 20th centuries, contemporary), each shelf by name. Each book's period is `period` in `scripts/catalog.json` (set by `scripts/fetch_periods.py` from Sefaria's index, a few by hand) and is served from `data/periods.json`.
- *A guide that is only read.* On the first visit (not to someone who arrives by a link) the page offers a few short explanations, each in a card at the bottom of the screen, with a ring around the thing it is about: a passage, "⋯", the tabs, the settings. The page is scrolled so that the thing stands above the card; of a long passage only the first three lines are ringed. That is the short introduction. Its last card can go on to the long one: every topic in order, with the topic, its place among them and a way to skip it on each card. Stopped midway, it goes on later from the topic it was stopped at (`helech-va-ruach:guide-stopped`). The settings have a row for each of the two, and one for the list to choose a single topic from. The guide stands in a modal dialog, so nothing under it can be tapped. Each explanation shows the view or the window it speaks of (`stage()`), with an example where the visitor has nothing of their own yet, and closes it before the next one; it marks, saves and sets nothing, and at the end the page is where it was. An AI chat that stood open under the settings makes room for it, and comes back with its conversation when the guide ends. What is said about an entry of "⋯" shows a picture of the open menu with that entry marked. The card is purple, a colour none of the three apps uses, so it is not taken for a part of the page. `static/guide.js` shows the steps and `static/guide-lessons.js` holds them, both shared by the three apps; `static/app.js` gives them what differs here. (An earlier guide had the visitor use the real buttons, and got stuck on any tap out of order.)
- *A new version without a second opening.* An installed app left open in the background goes on running its old code. When the visitor comes back, `static/fresh-copy.js` compares the scripts and styles it runs with the server's (at most every ten minutes) and loads the page again, in the same place: at once if nothing was touched yet, or else when the app is next left, and never while a window is open or something is being written (`pageInUse` in `static/app.js`).
- *One shape for every setting.* The settings are groups of rows (`.settings-card`, `.settings-row`): a setting that is on or off is a switch, a choice between a few things is one bar, and what is long (the books to save, the AI keys) is folded. Longer explanations wait behind one switch. The guide is the first row.
- *Installing always says how it stands.* `static/install-offer.js` (shared by the three apps) fills a row near the top of the settings and in the menu of the apps: "installed" where there is a sign of it, and otherwise a button, which installs where the browser offers to and where it does not, shows how to do it by hand once pressed. The signs are the page open as the installed app, the browser's `appinstalled` event (both remembered on the device, and forgotten when the browser offers to install again) and Chrome's `getInstalledRelatedApps()`. The last also answers for ot-va-ot and shas-radar, on Android only and once their `assetlinks.json` lets this site ask; the manifest names them in `related_applications`, of which Chrome reads three. A bar, shown once on the third day of use, offers it too.
- The **list of books and chapters** is shipped with the page too (`static/library.json`, built by `scripts/build_library.py` and checked by a test), so the Study tab shows the books by period and the chapters at once, even while the server is asleep; only a chapter's text needs the server, and the waking notice shows while it waits. `/api/library` and `/api/read/units` are the fallback.
- The month calendar of each daily cycle is **shipped with the page** (`static/calendar/<cycle>.json`, built by `scripts/build_calendar.py` and checked by a test), so a month opens at once and offline; `/api/daily/month` is the fallback. The list of cycles ships the same way (`static/calendar/cycles.json`), so the daily view's picker and calendar appear while the server sleeps. The next 45 days of every cycle ship too, with their pages (`static/daily/<cycle>.json`, about 4 MB in all, built by `scripts/build_daily_window.py` and checked by a test; build again to move the window on), so a day in that window opens, and its pages are kept ready, without the server; only a day outside it waits for the server. Three seconds after the page loads the pages of the next seven days of the cycle the visitor follows are kept as `ahead` items in IndexedDB (not listed and not counted by the recent limit; the run is tried again after 15 s, 30 s, 1 min, 1 min, 2 min and 2 min while the page stays open), and a day's button says "✓ מוכן בלי חיבור" once its page is on the device. The book list of the reader opens as a picker with a box to find a book by its name or by one of its `aliases` (the author, an abbreviation such as רמב״ם or שו״ע, a transliteration; set in `scripts/catalog.json`), or by its author (`author`, Hebrew and English, in the same catalog; the picker also lists the books **by author**), and lists first the central books of the field (`core`, a rank in `scripts/catalog.json`, shipped in `static/library.json`), then the rest by period. A book's first page ships too (`static/first-pages/<book>.json`, built by `scripts/build_first_pages.py`, checked by a test; pages over 100 KB are left out), and every page read is kept in the browser's IndexedDB beside the saved ones (`kept: false`), as many as the settings choose (5, 10, 20 or 50; 10 by default) and listed under "נקראו לאחרונה", so a book opens and a page read lately reopens without the server. The page the visitor was reading opens at launch when there is no link or search, drawn from that copy before the list of units arrives.
- Each list in the saved panel (saved, recent, notes) shows its newest 10 (`SAVED_SHOWN` in `static/app.js`); the rest sit behind a "show more" button (`reader.savedMore` / `reader.savedLess`).
- A **daily-study** view maps nine worldwide cycles (Daily Rambam, Daily Tanya, Kitzur
  Shulchan Arukh, Arukh HaShulchan, Shemirat HaLashon, Chafetz Chaim, Sefer
  HaMitzvot, Dirshu's Mishnah Berurah) onto those books for 2025–2031; a page the
  edition lacks is listed with a link to Sefaria. The view shows the month as a grid like Shas Radar's, led by the Gregorian or the Hebrew calendar with
  the other beside each day, the Hebrew year in letters, and a day can be marked learned (kept on the device only, `localStorage`). When Az Kavanu opens
  the page with `?kavanu=<track>&day=<date>` the view offers a button that marks the day learned and
  returns to Az Kavanu (`#done=<track>&day=<date>`, as in Shas Radar); Az Kavanu does not link here yet.
- Optional: ask a language model what connects the results the visitor
  ticked, using the visitor's own key, from the browser.

**Non-functional.**

- The settings dialog lists the author's other apps (Shas Radar, Ot va-Ot, Helech va-Ruach, Az Kavanu) as links, this one left out (`OTHER_APPS` in `static/app.js`, names and descriptions in `static/i18n.js`).
- *No runtime network for search.* Each book ships in the repository as one
  gzipped JSON; search has no upstream to be slow, rate-limited or down.
- *Memory-bounded.* The deploy target is a 512 MB Render plan. A book is loaded
  on first use and then stays in memory, so `ENABLED_BOOKS` is the memory
  switch. The service runs on Render (<https://helech-va-ruach.onrender.com>);
  `/api/health` reports its memory to the operator, who sends the `HEALTH_TOKEN` secret
  (`app/operator_token.py`): the figures would tell an attacker how near the limit it is. Read there on 2026-11-30 (commit `8d9d99d`) after one
  search in each of the seven searchable books: 81 MB with only the default book, 130, 165
  and 194 MB as the Shulchan Arukh, Mishneh Torah and Tur load, and **377 MB (412 MB peak)**
  once Arukh HaShulchan, 3.5M words, is loaded: about 49 bytes per word. Arukh HaShulchan was
  then taken out of search and six books added; that set of twelve read **263 MB (282 MB peak)** on
  Render (commit `1a6ee71`) after a search in each, of the 512 MB plan. Twelve more were then made
  searchable; all twenty-four read **362 MB (363 MB peak)** on Render
  (commit `7476677`) after a search in each (356 MB locally). Six more books of Rav Kook were then made
  searchable: all thirty read **377 MB (377 MB peak)** on Render (commit `ec84551`) after a search in
  each (352 MB locally). Four more books were then made searchable and replaced by Peninei Halakhah (the same 1.2 million
  words): all thirty-one read **440 MB (440 MB peak)** on Render (commit `1464a85`, 2026-12-01) after a search in
  each (407 MB locally), which leaves about 70 MB of the 512 MB plan. Reading adds nothing measurable: two reads of
  large books after loading left it at 377 MB.
  Nothing bounded that figure, so the book cache is now an LRU (`MAX_CACHED_BOOKS`, 12; the default
  book is never dropped) behind a memory guard (`app/memory_guard.py`): above
  `MEMORY_SOFT_LIMIT_MB` (420) the least recently used book is dropped before another loads, and
  above `MEMORY_HARD_LIMIT_MB` (480) the load is refused with a 503 (`code: "memory"`,
  `Retry-After: 30`) rather than the container being killed. The searched-across set was cut to
  the heavy books plus Sefer HaChinukh and the two Maharal books with a search dataset
  (`ENABLED_BOOKS` in `render.yaml`; Tur left out); every other book is still read, and searched
  inside the reader. Measured locally with that set, after a search across all ten: 334 MB resident, 84 MB
  with only the default book, no evictions, no refusals; not yet read on Render.
  Each book's load cost (`Book.expected_mb`) was measured one book at a time (locally; the thirty-one sum to
  about 520 MB there against 440 MB on Render, so treat them as an upper bound). Adding the five
  Maharal books that have only a reading archive (Be'er HaGolah, Netzach Yisrael, Tiferet Yisrael,
  Ner Mitzvah, Drashot HaMaharal; 741 thousand words) would add roughly 30-65 MB, by the 40-90 MB
  per million words of the existing books; that is an estimate, not a measurement, and no datasets were built.
- *Privacy.* The server never calls an AI model and holds no key; a visitor's
  key stays in their browser.
- *Sync without a server.* `static/drive-sync.js` copies what the visitor saved to the app's hidden Google Drive folder (scope `drive.appdata`) straight from the browser, when they connect it in the settings; `static/config.js`'s `GOOGLE_CLIENT_ID` turns it on. Nothing else is synced and no server of ours is involved.

**Not built yet:** the Peri Megadim, Machatzit HaShekel and Nekudot HaKesef (they comment on the Magen Avraham, Turei Zahav and Shakh, not on the seifim), and search across all the books at once. Orot HaKodesh has no text of its second volume in Sefaria.
- *An Android app from the same page.* `mobile/` packages `static/` with Capacitor and adds
  `mobile/src/native.js` (API address, Google sign-in, scheduled reminders); it calls the Render
  service from the origin `https://localhost`.

## Static view

```mermaid
flowchart LR
    subgraph Browser
        UI["static/ — index.html, app.js, i18n.js, sw.js"]
        AI["static/vendor/model-picker — AI settings island"]
    end
    subgraph Service["FastAPI service (app/)"]
        MAIN["main.py — HTTP boundary"]
        BOOKS["books.py — registry, lazy loading"]
        CORPUS["corpus.py — units, word index"]
        READ["read_store.py, reader.py — one page at a time"]
        DAILY["daily.py — daily-study cycles"]
        SEARCH["search.py — matching, KWIC"]
        HEB["hebrew.py — normalization"]
        CITE["citation.py — refs and citations"]
        PROMPT["ai.py — prompt builder"]
    end
    DATA[("data/*.json.gz")]
    ARCH[("data/read/*.zip")]
    CYCLES[("data/daily-hebcal.json.gz")]
    SEFARIA[("Sefaria export")]
    UI -->|same origin /api| MAIN
    MAIN --> BOOKS --> CORPUS
    MAIN --> SEARCH --> CORPUS
    MAIN --> PROMPT
    MAIN --> READ
    MAIN --> DAILY --> READ
    CORPUS --> HEB
    CORPUS --> CITE
    BOOKS -->|read once, on first use| DATA
    READ -->|one page per request| ARCH
    DAILY --> CYCLES
    SEFARIA -.->|scripts/build_dataset.py, build time only| DATA
    SEFARIA -.-> ARCH
    AI -.->|visitor's own key, from the browser| VENDOR[("AI vendor")]
```

Directory map: see [`STRUCTURE.md`](STRUCTURE.md) (generated; CI fails on drift).

The same `static/` directory is served two ways: by the app itself, and by
Vercel as the public front end, where `vercel.json` rewrites `/api/*` to the
Render service so the browser only ever talks to the origin it loaded the page
from. `app/main.py` still carries a small CORS allowlist for a split setup.

## Dynamic view

```mermaid
sequenceDiagram
    participant B as Browser
    participant M as main.py
    participant L as BookLibrary
    participant S as search.py
    B->>M: GET /api/search?q=…&book=…
    M->>M: parse_queries (split, validate Hebrew, max 5)
    M->>L: corpus(book)
    alt first request for this book
        L->>L: read data file, tokenize, index (one lock per book)
    end
    L-->>M: Corpus
    M->>S: search(corpus, queries, before, after, limit, unit, offset)
    S-->>M: groups of KWIC results with citations
    M-->>B: JSON
```

The default book is loaded at boot (`lifespan` in `app/main.py`), so the first
visitor does not pay for it.

## Data storage

- **Primary store:** `data/<book>.json.gz`, one file per book, committed.
  Header fields come first and the `units` list last, so `/api/books` can
  describe a book without loading it (`app/books.py: read_header`).
- **In memory:** per unit, an interned token stream, packed refs and a word
  index (`app/corpus.py`).
- **Cache, blob storage, backup/DR:** none. The datasets are rebuildable from
  Sefaria with `scripts/build_dataset.py`, and the repository is the backup.
- **Browser:** `localStorage` for the language, the selected book and the AI
  settings; nothing about searches is stored yet (saved pages and searches
  return with the reader).

## Configuration and secrets

| Key | Where | Effect |
| --- | --- | --- |
| `ENABLED_BOOKS` | environment, `render.yaml` | Comma-separated book ids; unset = the default book only. A bad id or missing data file stops startup. |
| `ALLOWED_ORIGINS` | environment | Extra CORS origins; unset uses the default in `app/main.py`. |
| `RATE_LIMIT_PER_MINUTE`, `RATE_LIMIT_BURST` | environment | Requests per client per minute (default 600; `0` = off) and at once (default 200) before `/api/` answers 429 (`app/rate_limit.py`). |
| `FEEDBACK_GITHUB_TOKEN`, `FEEDBACK_GITHUB_REPO` | environment (secret) | A token that can only create issues, and the repository that receives feedback (default: this app's). Without a token the form says so and points to the email address |
| `RENDER_GIT_COMMIT` | set by Render | Echoed by `/api/health`. |
| `HEALTH_TOKEN` | environment, the Render dashboard (never the repository) | The secret that unlocks the memory figures of `/api/health` and `/api/health/memory` (`app/operator_token.py`): at least 32 printable ASCII characters; unset, the figures are never served. |

`HEALTH_TOKEN` is the server's only secret. A visitor's AI key is theirs, in their
browser.

## Validation at the edge

`app/main.py` validates every request before the service layer sees it: the
query must contain Hebrew letters and at most five terms (`parse_queries`),
`before`/`after`/`limit` are clamped (`app/search.py`), `within` is bounded,
an unknown book is a 400 with a stable code, and `POST /api/analyze/prompt`
rejects any field it does not know (`extra="forbid"`), so a stale client that
still sends a key gets a 422 and the key is never used. Datasets are trusted
input produced by the build script, which checks each version's license
against the book's allowed list.

## Integration-test strategy

`tests/test_search.py` drives the real app (`TestClient`) against the real
committed datasets, so a regression in the data, the index or the HTTP layer
shows up in one place. Pure pieces have their own file per module
(`test_hebrew.py`, `test_citation.py`, `test_corpus.py`, `test_books.py`,
`test_ai.py`, `test_build_dataset.py`). The front end has no unit tests; it
was checked by driving a browser. CI runs ruff, `mypy app`, pytest with a
95% coverage floor, a docs-tree drift check and a frontend-bundle drift check.
