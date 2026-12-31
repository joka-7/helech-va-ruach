<img src="static/icons/icon-192.png" alt="" width="88">

# הלך ורוח (Helech va-Ruach) — search and study halakhah, mussar and Jewish thought

A mobile-first Hebrew web app for searching books of **הלכה**, **מוסר** and
**מחשבת ישראל** for a word, name, or phrase, and reading each match in
**context** — a configurable number of words before and after, with the full
surrounding paragraph on demand. Every result carries a citation in the book's
own numbering (siman and seif, chapter and section) and a direct link to that
place on Sefaria.

Same architecture as [shas-radar](https://github.com/joka-7/shas-radar) (the
Talmud) and [אות ואות](https://github.com/joka-7/ot-va-ot) (Tanakh verses): one
small FastAPI service, the API and the UI on the same origin, and every book
bundled locally so the running app never touches the network for search.

## Status

**Reading:** 256 books (93 of הלכה, among them the Rishonim, the Acharonim, books of mitzvot and Peninei Halakhah; 36 of מוסר; 46 of מחשבת ישראל, among them ten of Rav Kook's; and 81 of חסידות: Breslov, Chabad, Izhbitz, Tzadok HaKohen, the Piaseczno Rebbe and the early works), and 52 commentaries, read a chapter at a
time, with eight commentaries on the Mishneh Torah (Maggid Mishneh, Kessef Mishneh, Hasagot
HaRa'avad, Lechem Mishneh, Migdal Oz, Mishneh LaMelech, Ohr Sameach, Kiryat Sefer) shown under
each halacha, five commentaries on the Tur (Beit Yosef, Darkhei Moshe, Bach, Drisha, Prisha) shown under each siman, and forty-one on the Shulchan Arukh shown under each seif, by part (Mishnah Berurah, Kaf HaChayim, Magen Avraham,
Turei Zahav, Be'er HaGolah, Ba'er Hetev, Sha'arei Teshuvah, Ateret Zekenim, Chok Yaakov, Eshel
Avraham, Biur Halacha, Beur HaGra, and for Yoreh De'ah, Even HaEzer and Choshen Mishpat the Shakh, Pitchei Teshuva, Beit Shmuel,
Chelkat Mechokek, Kereti, Peleti, Torat HaShlamim, Me'irat Einayim, Urim, Tumim, both Netivot HaMishpat and Ketzot HaChoshen; and sixteen more, among them Rabbi Akiva Eiger, Chatam Sofer, Eliyah Rabbah, Levushei Serad and Yad Ephraim). Those the text does not mark are numbered by siman only, so their comments are shown together at the top of the siman. Turei Zahav, Be'er HaGolah, Ba'er Hetev and Beur HaGra cover
all four parts of the Shulchan Arukh; Kaf HaChayim covers Orach Chayim from siman 319 and Yoreh De'ah. **Calendar:** nine worldwide cycles mapped onto those books. **Search:** thirty-one of
the books (below).

| Group | Searchable book (id) | Cited as | License | Words |
| --- | --- | --- | --- | --- |
| הלכה | Kitzur Shulchan Arukh (`kitzur-shulchan-arukh`) | `קיצור שלחן ערוך ה:י` (siman:seif) | Public Domain | 164,986 |
| הלכה | Shulchan Arukh (`shulchan-arukh`), 4 parts and an introduction | `שולחן ערוך, אורח חיים ד:א` | Public Domain; the introduction is `unknown` | 724,818 |
| הלכה | Mishneh Torah (`mishneh-torah`), 88 texts grouped by sefer | `משנה תורה, הלכות תשובה א:א` | Public Domain; 5 texts CC-BY-SA, 5 `unknown` | 784,417 |
| הלכה | Tur (`tur`), 4 parts with introductions | `טור, אורח חיים ד:א` | Public Domain | 705,505 |
| הלכה | Mishnah Berurah (`mishnah-berurah`) | `משנה ברורה ד:א` (siman:seif katan) | Public Domain; simanim 1–186 are `unknown` | 708,333 |
| מוסר | Mesillat Yesharim (`mesillat-yesharim`) | `מסילת ישרים, הקדמה מ״ג`, chapter:section for the body | Public Domain | 31,879 |
| מחשבת ישראל | Kuzari (`kuzari`) | `הכוזרי א:ג` (maamar:section) | CC-BY-SA (credit required, share-alike) | 47,703 |
| מוסר | Shemirat HaLashon (`shemirat-halashon`) | chapter:section | `unknown` | 83,355 |
| מוסר | Orchot Tzadikim (`orchot-tzadikim`) | chapter:section | CC-BY-SA | 63,944 |
| מחשבת ישראל | Duties of the Heart (`duties-of-the-heart`) | chapter:section | CC0 | 85,451 |
| מחשבת ישראל | Nefesh HaChayim (`nefesh-hachayim`) | chapter:section | Public Domain | 62,942 |
| מחשבת ישראל | Orot (`orot`) | chapter:section | CC-BY-SA | 59,956 |
| הלכה | Sefer HaChinukh (`sefer-hachinukh`) | mitzvah:section | CC0 | 244,434 |
| מחשבת ישראל | Netivot Olam (`netivot-olam`) | chapter:section | Public Domain | 231,499 |
| מחשבת ישראל | Horeb (`horeb`) | chapter:section | `unknown` | 228,952 |
| מחשבת ישראל | Gevurot Hashem (`gevurot-hashem`) | chapter:section | Public Domain | 202,593 |
| מחשבת ישראל | Sefer HaIkkarim (`sefer-haikkarim`) | chapter:section | CC-BY | 175,393 |
| מחשבת ישראל | Guide for the Perplexed (`guide-for-the-perplexed`) | chapter:section | Public Domain | 143,763 |
| מחשבת ישראל | Olat Reiyah (`olat-reiyah`) | chapter:section | `unknown` | 152,948 |
| מחשבת ישראל | Shemonah Kevatzim (`shemonah-kevatzim`) | section | `unknown` | 314,537 |
| מחשבת ישראל | Midbar Shur (`midbar-shur`) | section | Public Domain | 107,178 |
| מחשבת ישראל | For the Perplexed of the Generation (`lenevukhei-hador`) | section | `unknown` | 52,474 |
| חסידות | Tanya (`tanya`) | chapter:section | CC-BY-NC (non-commercial) | 75,057 |
| חסידות | Sefat Emet (`sefat-emet`) | chapter:section | Public Domain | 782,061 |
| מחשבת ישראל | Orot HaKodesh (`orot-hakodesh`), volumes 1 and 3 (Sefaria has no text of volume 2) | gate:section | CC-BY-SA | 76,048 |
| מחשבת ישראל | Orot HaTeshuvah (`orot-hateshuvah`) | chapter:section | `unknown` | 1,482 |
| מחשבת ישראל | Orot HaTorah (`orot-hatorah`) | chapter:section | CC-BY-SA | 12,119 |
| מחשבת ישראל | Musar Avikha (`musar-avikha`) | chapter:section | Public Domain | 14,636 |
| מחשבת ישראל | Middot HaRa'ayah (`middot-haraayah`) | section | Public Domain | 8,968 |
| מחשבת ישראל | Ma'amar Hador (`maamar-hador`) | section | CC-BY-SA | 3,393 |
| הלכה | Peninei Halakhah (`peninei-halakhah`), 17 volumes | chapter:section | CC-BY-NC (non-commercial) | 1,119,428 |

The texts come from [Sefaria's public export](https://github.com/Sefaria/Sefaria-Export).
The other 264 books are readable only, from `scripts/catalog.json`; `/api/library` lists all of
them. Licenses are Sefaria's own version records. A book whose parts come from
versions under different licenses lists the others (`otherLicenses` in
`/api/books`), and the footer credits them with the selected book. Parts
recorded as `unknown` are included on purpose, credited as such.

## Quick start

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000>. The datasets are already in `data/`, and running
the app needs no Node. `ENABLED_BOOKS` (comma-separated ids, see `render.yaml`)
chooses which books are served; unset means only the default,
`kitzur-shulchan-arukh`. Memory is bounded for a 512MB container: loaded books sit in an LRU
behind a memory guard (`MEMORY_SOFT_LIMIT_MB`, `MEMORY_HARD_LIMIT_MB`, `MAX_CACHED_BOOKS`, see
`.env.example`), `GET /api/health/memory` reports it to the operator (`HEALTH_TOKEN`, below), and a load that cannot fit is a 503
(`code: "memory"`) rather than a killed server.
A grid button in the header opens a menu of the author's other apps, copied from the settings dialog's list each time it opens. Above a search's results, "Search the Talmud too" and "Search the Tanakh too" open Shas Radar (`#q=<term>`) and Ot va-Ot (`#t=<term>`) in a new tab, which run the search on arrival (`SHAS_RADAR_BASE`, `OT_VA_OT_BASE` in `static/config.js`); only the first of several comma-separated terms is carried over. In a search's results the count of matches with a prefix letter is a button: it opens those matches below the exact ones (they come after every exact match, often past the first page), as a list with its own "show more", and the main list stops short of them. The search term has the same four tools as in the other apps (save, share, download, a list of saved and recent searches); a search is kept as the response it got, in the same IndexedDB store as the pages (`kind: "search"`), so it shows again offline.

**Saved for use with no network, on the visitor's tap.** The settings' "שימוש בלי אינטרנט" section lists the books of `/api/library` by group, each on a row with its own choices and their sizes before anything is tapped: the book, its English where there is one, and the commentaries on it where there are any (`static/offline/sizes.json`, from `python -m scripts.build_offline_sizes`; `tests/test_offline_sizes.py` checks it is current). The ones ticked are saved by one button, as `/api/read` and its translation and commentary endpoints answer them; switches that only change behaviour sit apart under "download settings". The reader's "save on this device" opens the same choices for the book it shows, and a bar points to the settings once, on a later day than the first visit. Nothing is saved without a tap. `static/offline-store.js` (shared with shas-radar and ot-va-ot) does the saving: six requests a second, a 404 skipped, a 429 or gateway error retried; the answers go into the `helech-va-ruach-offline-v1` cache under the request with its query sorted, which the service worker never clears, and the browser is asked to keep it. A saved answer opens at once and the server is asked for it again behind it, to refresh the copy for the next time; what is on screen stays. A search in a saved book is answered by the device when the server fails or takes over four seconds (`static/saved-first.js`, shared by the three apps). Each row shows its size once saved, with a delete; the section shows what the site uses on the device and a delete-all. The same section holds "הורדה אוטומטית של הימים הקרובים" (`helech-va-ruach:keep-ahead`, off by default): only when it is on does the page keep the coming days' pages ready in the background, as it used to do on every visit. With "רק כשיש Wi-Fi" (`helech-va-ruach:keep-ahead-wifi`, on by default) it runs only where the browser reports Wi-Fi or ethernet, which only Chrome on Android does, so on an iPhone it does not run until that box is cleared.

```bash
pip install -r requirements-dev.txt ruff mypy pytest-cov
ruff check . && mypy app && pytest --cov=app --cov-fail-under=95
```

## How a book is packaged

`scripts/catalog.json` lists every book (id, names, group, which Sefaria texts it is
made of, which licenses are allowed). `scripts/build_dataset.py` is a **build-time**
tool: for a book it fetches Hebrew versions from Sefaria's export, checks each
version's license against the book's allowed list (and stops if it is not on it),
strips Sefaria's markup and footnotes, and writes two things:

- `data/read/<book>.zip`, for **reading**: a header and one small member per page
  (a chapter, or a block of fifty sections for an introduction). The server opens a
  page without loading the book, so reading costs almost no memory.
- `data/<book>.json.gz`, for **search**, only for books the catalog marks
  `searchable`. These are read whole, indexed and held in memory (see "Memory").
- `data/read-en/<book>.zip`, the **English translation** where Sefaria has one that lines up with the
  Hebrew: `python -m scripts.build_english --book kuzari` (or `all`). It is laid out like the reading
  archive, a page matched to the Hebrew page by its ref, and a book is written only when the
  translation covers at least half of its Hebrew sections (52 of the 308 books are). The versions
  allowed are Public Domain, CC0, CC-BY, CC-BY-SA and CC-BY-NC, and the page shows the license.
  When the page is not in Hebrew the reader lays the translation over each section it has the same
  ref for (`showReaderTranslation` in `static/app.js`); the rest stays Hebrew. A **Hebrew | English** switch above the text picks the language, and a search result in English shows the matching section's English under the Hebrew (`resultTranslation`). Outside the Hebrew interface a "Search in" switch (Hebrew | English, for a book that has a translation: `hasEnglish` in `/api/books`) sends `lang=en` to `/api/search`. `app/english_search.py` builds, on a book's first English search, one SQLite FTS5 file for it (in the system's temporary directory, rebuilt when the book's archive changes) and each query reads it from disk, so it holds no memory (porter stemming, so "love" also finds "loves"; several words are a phrase; comma separates terms). A result is the English section with its words around the match, plus the Hebrew section and citation, and carries `"lang": "en"`.

```bash
python scripts/build_dataset.py --book kuzari tur        # from Sefaria
python scripts/build_dataset.py --book all               # every book in the catalog
python scripts/build_dataset.py --archive-from-dataset --book kuzari   # from data/kuzari.json.gz, no network
```

Where Sefaria has one text in several versions that each cover part of it, the catalog lists
them in priority order and a page the first lacks is taken from the next. Each page keeps the
license of the version it came from (`pageLicenses` in the archive, `otherLicenses` in
`/api/books`): Arukh HaShulchan's Yoreh De'ah is 305 of 403 simanim, half of them from a
CC-BY-SA version, and the Mishnah Berurah's simanim 1–186 are from a version recorded as
`unknown`.

A **commentary** is a book like any other (group `commentary`) whose catalog entry says
`commentaryOn`. Each of its units names the unit it comments on (`commentsOn`, from its title:
"Kessef Mishneh on Mishneh Torah, Sabbath" is on "Mishneh Torah, Sabbath"). Its comments are
numbered `(chapter, halacha, n)`, so each goes under the halacha with the same number; one that
names a halacha the page lacks is shown at the top of the page, apart, with a note.

The commentaries on the Shulchan Arukh are numbered by their own comment numbers, not by its
seif, so that does not work for most of them (Biur Halacha and Beur HaGra are numbered
`(siman, seif, n)` and do go by number). Sefaria's text of the Shulchan Arukh marks, at the word each note hangs
on, which comment it is (`<i data-commentator="Mishnah Berurah" data-label="א">`). The builder
keeps those markers (`notes` in the reading archive only, not in search) for a commentary whose
catalog entry has `marker`, and the server puts each comment under the seif whose marker names
it. A marker has a Hebrew label (`data-label="א"`) or just a number (`data-order="3"`). For the
Mishnah Berurah over all 697 simanim of Orach Chayim 17,316 markers match 17,381 comments; 78
(0.45%) no marker names, 67 of them in siman 36. Where a commentary's markers are missing from a
part (Turei Zahav on Choshen Mishpat has none) its comments are shown together at the top of the
page, with a note.

A text with named parts is split into one **unit** per leaf of its schema tree:
Mesillat Yesharim becomes "מסילת ישרים, הקדמה" and "מסילת ישרים", each with its own
Sefaria title and citation scheme (`section`, `chapter` or `chapter-segment`, by how
deep the numbering is). A book is a list of texts or a whole category (Mishneh Torah is
88 texts); a text with several versions gets the one with the best license, or the exact
versions the catalog lists, in priority order, when no one version covers all of it (the
Tur and Arukh HaShulchan). See [`docs/LLD.md`](docs/LLD.md).

## The "⋯" menu above the text

Beside the page's name there is one button, "⋯", and under it "mark as learned". Saving, sharing, a
note, the AI, downloads and the saved list open from the menu, each with its name. What is in use stays
on the page: the ribbon of a saved page, a note that was written, the AI while it is on. The small arrow
beside the page's name shows all the buttons on the page in place of "⋯", and hides them again; so does the
switch in the settings. The hidden buttons keep their room in the line, so nothing in it moves. Only the
book's name stands beside them (smaller, if it would take more than two lines); the rest, with the chapter, is on
a line of its own under them (`static/page-name.js`). The choice is remembered on the device. The menu is
`static/reader-menu.js` (shared by the three apps).

"Previous" and "next" stand above the text and at its end, in the same size, and each says where it goes.
A long name is written smaller, so the buttons do not grow (`static/reader-steps.js`, shared by the three apps).

## Coming back to where you stopped

The reader remembers the line at the top of the screen as it is scrolled, one for each part of a
book. Opening the reader, or choosing that part of a book, its book or its field (halacha, musar and
so on), goes back to the line and tints it for a moment. A tap on the number of a line, or "I
stopped here" in the row that opens with a tap on its text, chooses the line as well: one on a page,
any number in a book. The chosen lines are listed in one row above the page until they are removed.
Both travel with the Google Drive sync (at most once a minute while reading, and when the app is
left), so the page read last on one device opens on the other. The storage and the scrolling are
`static/bookmarks.js` (shared by the three apps); what a place is belongs to `static/app.js`
(`bookmarkPlace`, `openBookmark`).

## Position line

Under the title of an open page the reader shows a quiet line (`positionNote` in `static/app.js`, `.reader-position`): the page's place among its unit's pages ("3 of 221", from `/api/read/units`) and the words on the page and, once any page of the unit is marked learned, "n of N learned". The "מקום בספר, גודל וזמן קריאה" switch in the settings (`helech-va-ruach:show-numbers`, off by default) shows it. Outside Hebrew the header title and logo are set smaller on a narrow screen (`html:not([lang="he"])` rules in `static/styles.css`) so they keep clear of the buttons on both sides. The line also shows a learning streak ("n-day streak", from the dates of the learned marks, once it is two days or more); a thin bar at the top of the screen (`.reader-progress`) shows how far down the page the visitor has come. It follows the same checkbox.

The reader's search box (`#reader-search-form`) has a scope menu on the button beside it (`#reader-scope-button`): "this page" looks in the text on screen, ignoring niqqud and cantillation, marks every match and steps through them with the arrows that appear inside the box, with the book and chapter line fixed at the top once the title has scrolled away (`updateCiteBar` in `static/app.js`; a tap goes back up; it clears the phone's status bar with `env(safe-area-inset-top)`) and the search row sticking just below it during a find, so the arrows stay where they were pressed, and the match stays marked when the page turns (`findOnScreen` in `static/app.js`; a match inside one text node only); "this book" and "all books" run the text search.

On a page with two or more paragraphs a small round button at the foot of the screen (`updateParagraphBar` in `static/app.js`, `.reader-paras-fab`) shows the paragraph in view; tapping it opens a panel (`.reader-paras`) with big ▲ ▼ buttons for the previous and next paragraph and and a tap on the count opens the list of the paragraphs by their label and opening words, a tap on one scrolls to it. The paragraph a jump lands on is shaded for a moment (`flashParagraph`), because near the end of a page it may already be on screen and the page cannot scroll further. The panel is only a row of buttons so it covers little of the page; whether it is open is kept in `helech-va-ruach:paras-open`.

In the Shulchan Arukh the Rema's glosses, which sit inside the seif and each open with the word "הגה" and end at the next colon, are set apart (`appendWithGlosses`, `.reader-rema` in `static/styles.css`): a little smaller and in the accent colour. This is a reading of the text's punctuation, not a marking in the data, so a gloss that contains a colon ends early.

In the reader the left and right arrow keys (toward the button: with Hebrew, left is next) and a quick sideways swipe turn the page (`turnReaderPage` in `static/app.js`); keys are ignored in a field or while a dialog is open, and a swipe is ignored over a button, link or selected text.

An ⓘ button in the reader (`#reader-info`, `renderReaderInfo` in `static/app.js`) opens a dialog with the numbers of what is on screen (the open book: group, period, parts, pages in the part) and of the library by group, from `/api/library` and `/api/read/units`. It is hidden while the "מקום בספר, גודל וזמן קריאה" switch in the settings is off. It also gives the book's author (`author` in `library.json`, where known) and a list of its parts with their chapter counts (the first 12, then "and n more parts").

## Calendar

The **Calendar** tab shows what a worldwide cycle reaches on a date and opens it in the
reader. The cycles are those of [`@hebcal/learning`](https://github.com/hebcal/hebcal-learning)
for books held here: Daily Rambam (one chapter, and three), Daily Tanya, Kitzur Shulchan Arukh,
Arukh HaShulchan, Shemirat HaLashon, Chafetz Chaim, Sefer HaMitzvot, and Dirshu's Daf
Halacha (Mishnah Berurah). `scripts/build_daily.mjs` exports them for 2025–2031 into
`data/daily-hebcal.json.gz` (`npm install --no-save @hebcal/learning`, then
`node scripts/build_daily.mjs`); `app/daily.py` maps each reading onto a book, unit and
page. A test maps every day of every cycle and fails on one it cannot map. A day opened this way also shows a button "Review yesterday's study" in the reader (`#reader-day-switch`, `startReaderDay` in `static/app.js`): it opens the nearest earlier day of the cycle (within a week) that has pages to open, and then reads "Back to today's study"; the button goes away once the reader leaves the two days' pages. A day with a single reading has its "Open in reader" button beside "learned"; a day with several has one in each row. A day opened with "Open in reader" is marked learned when all of its pages are marked learned in the reader (and unmarked when one is unmarked). On a screen 1000 px or wider the day's card sits beside the month (`static/styles.css`).

**What was learned on a day.** Each page marked learned in the reader keeps the moment it was marked, so the
day's card (`#daily-learned-log`) lists the pages marked on that date and a dot sits on the day's cell
and the days marked in the daily calendar, listed by the cycle's name (`learnedOn` in `static/app.js`).
Nothing extra is stored, so unmarking removes it from the calendar too, and keys of an unexpected shape are
ignored. The mark and its counter are repeated below the text (`#reader-done-bottom`) and follow each other.
Coming back from Az Kavanu marks the day only, not its pages: a day is often a few halakhot of a siman, so the siman is marked learned, and counted, only by its own buttons. The same holds for a page opened from the daily calendar: its button marks the day, except in the Rambam, which goes by whole chapters. The way back is offered only on the day Az Kavanu sent the visitor to. Learned marks are synced by Google Drive when it is connected.

While the network is slow the service worker (`static/sw.js`) shows the saved copy after `NETWORK_WAIT_MS`,
and for the next `SLOW_MODE_MS` it answers from the saved copies at once. The list of daily cycles and the first
cycle's days are kept from the first visit; another cycle's days, once it has been opened.

Known gaps, which show in the app rather than hiding:

- A reading whose page is not in the edition held here is listed as unavailable with a link
  to Sefaria: 1 day of Arukh HaShulchan and 2 of Daily Rambam over 2025–2031.
- Dirshu's cycle ends on 2027-08-31 in the library.
- The Kitzur's extra weeks in March 2027 and March 2030 give only paragraph numbers, with
  no siman, so they are shown as notes. Fourteen Kitzur days (over 2025–2031) have a typo in
  the library's end of the reading (`1234:3` for `124:3`), and show the start.
- A part of Sefer HaMitzvot's cycle that is not a mitzvah (the text of a prayer) is a note.

## Matching

- **Exact**: the query, normalized, equals the word.
- **With an attached prefix**: the word *ends with* the query, so `שבת` also
  finds `בשבת` and `לשבת`. What stands before it must be prefix letters
  (ו ה ב כ ל מ ש, Aramaic ד), so `מחשבת` is not a match.
- **Exact phrase**: several words match that consecutive sequence; the first
  word also gets the attached-prefix treatment.

A comma or semicolon separates up to five independent queries. Niqqud is
ignored when matching and kept when displaying. An abbreviation's geresh or
gershayim stays inside the word, so `רמב״ם`, `רמב"ם` and `רמבם` find the same
text. `GET /api/proximity` finds two words within N tokens of each other.

Tapping a word in a result's text (`searchTappedWord` in `static/app.js`) searches for that word as printed, with its niqqud and without its cantillation, the same as in the Tanakh app.

## API

```http
GET  /api/health                         -- status, loaded books, commit; with `Authorization: Bearer $HEALTH_TOKEN`, also the process's memory (residentMb, peakMb) on Linux
GET  /api/health/memory                  -- RSS against the memory guard's limits and the book cache; 404 without that header
GET  /api/books                          -- enabled books, their group, license and source
GET  /api/units?book=kuzari              -- a searchable book's units, for the filter picker
GET  /api/library                        -- every readable book, its group, license, and whether it is searchable
GET  /api/read/units?book=tur            -- a readable book's units and the pages each has
GET  /api/read/translation?book=kuzari&unit=...&page=1 -- the page's English translation by ref (empty where the book has none)
GET  /api/read?book=tur&unit=...&page=4  -- one chapter, with its citation, Sefaria link and the pages either side
GET  /api/search/all?q=...               -- a word or phrase in every searchable book that is loaded, with the number still loading
GET  /api/read/search?book=tur&q=...        -- a word or phrase inside one readable book, in reading order (limit, offset, unit)
GET  /api/read/commentary?book=mishneh-torah&unit=...&page=1&commentary=kessef-mishneh
                                         -- a commentary's comments on that page, under the sections they are on
GET  /api/daily/cycles                   -- the daily-study cycles and the dates each has readings for
GET  /api/daily/month?cycle=rambam-1&month=2026-11 -- each day of a month with a reading and its first portion's label, for the calendar
GET  /api/daily?cycle=rambam-1&date=2026-11-30   -- what a cycle reaches that day, as pages the reader can open
GET  /api/search?q=שבת,ברכה&book=kitzur-shulchan-arukh&unit=...&before=5&after=5&limit=50&offset=0
GET  /api/proximity?a=שבת&b=מלאכה&within=6&book=...
POST /api/analyze/prompt                 -- the AI prompt, for the browser to send with the visitor's own key
POST /api/chat/prompt                    -- the prompt for a free chat about the open page (the chat button in the header); the browser sends it with the visitor's own key
                                              (the chat dialog's "שמירת השיחה" keeps a conversation in the browser's IndexedDB `saved` store as a `chat` item, synced to Drive like the rest; nothing is stored server-side; a tap on a message offers copy, share and "select more", and "בחירה" picks several messages or all of them; "AI חיצוני ↗" sends the picked messages, or the whole chat, to an outside AI app with no key (the saved favourite opens with the text copied, otherwise the list of apps shows))

Reading copy and share: a tap on a passage (verse, segment) shows copy and share for it, the share button also offers the text of the whole page, and selected text gets a bar at the bottom (static/app.js, "Copy and share the text being read"); every copy ends with its source and keeps the vocalization as shown.
```

Errors come back as `{"error": "…", "code": "…"}` (`empty`, `too_many`,
`invalid_query`, `unknown_book`, `unknown_unit`, `page_not_found`, `unknown_cycle`,
`no_reading`, `invalid_date`, `unknown_commentary`).

## Appearance

The settings dialog has a light / dark / device choice (`#theme-switch`; the device's own is the default). The choice is kept in `localStorage` (key `helech-va-ruach:theme`, set in `static/theme.js`, loaded in the `<head>` right after the stylesheet so the page is drawn once). The stylesheet's dark colours are `@media (prefers-color-scheme: dark)` rules: `theme.js` makes them always apply or never apply, and sets `color-scheme` for the browser's own controls and the `theme-color` meta tags; with no choice it touches nothing.

## AI connections (optional)

"Find connections between results" builds a prompt from the results the visitor
ticked (`app/ai.py`); the **browser** sends it to the AI vendor with the
visitor's own key (`frontend/src/browserAi.ts`). The server never calls a model
and never holds a key; a key lives only in that browser's `localStorage`
(`helech-va-ruach:ai-config`). If every provider fails because its model has been
retired, the browser asks the vendor's own model list (with the visitor's key;
`frontend/src/modelDiscovery.ts`), picks its newest fast model, saves it and retries
once, so the saved model does not go stale. Without a key the app offers "ask an
external AI" links instead.

The AI settings dialog is a small React island in [`frontend/`](frontend/)
whose only output is `static/vendor/model-picker/`, committed like any other
asset (`cd frontend && npm ci && npm run build`). The rest of `static/` has no
build step, and CI fails if the committed bundle differs from a fresh build.
The free chat that a visitor without a key picks (`frontend/src/FreeChat.tsx`) is
in a box above the steps while there is no key, and under the keys once there is
one, when the steps are folded. Models are listed by readable names
(`frontend/src/names.ts`); their ids are what is saved. When every provider of the
visitor's fails, the app says why as far as the providers' own words tell
(`frontend/src/failureCause.ts`), with a button to the keys in the settings.

## Deploying

`render.yaml` describes a Render web service (the API and the UI) and
`vercel.json` a Vercel front end that proxies `/api/*` to it. The Render service
runs at <https://helech-va-ruach.onrender.com>.

Checked against that deployment on 2026-11-30 (commit `8d9d99d`, reading and daily study
included): `/api/library` lists 89 books and `/api/daily/cycles` answers. `/api/health` reports
the process's memory (to the operator, with `HEALTH_TOKEN`); read after a search in each of the first seven searchable books it was
**377 MB resident, 412 MB peak** against the 512 MB limit: 81 MB with only the default book,
130, 165 and 194 MB as the Shulchan Arukh, Mishneh Torah and Tur load, and 377 MB once
Arukh HaShulchan (3.5M words) is loaded. Arukh HaShulchan was then taken out of search (it is still read, and in the daily study), and six books were added (Mishnah Berurah and five small ones). That set of twelve, read on Render on 2026-11-30 (commit `1a6ee71`) after a search in each, is **263 MB resident, 282 MB peak**. Twelve more were then made searchable (Sefer HaChinukh, Sefat Emet, Tanya and nine of thought): the first twenty-four, read on Render on 2026-11-30 (commit `7476677`) after a search in each, are **362 MB resident, 363 MB peak** (356 MB locally). Six more books of Rav Kook (about 116,000 words) were then made searchable; all thirty, read on Render on 2026-11-30 (commit `ec84551`) after a search in each, are **377 MB resident, 377 MB peak** (352 MB locally). Four more books were then made searchable and replaced by Peninei Halakhah (1.2 million words, the same as the four): all thirty-one, read on Render on 2026-12-01 (commit `1464a85`) after a search in each, are **440 MB resident, 440 MB peak** (407 MB locally), which leaves about 70 MB of the 512 MB plan. Reading pages of two large books afterwards changed
nothing (a page is the only thing decompressed, at about 0.3 s a request). The first search in
`arukh-hashulchan` took about 65 s while it loaded on 2026-11-29, 14–19 s for the
mid-size books (it is no longer searchable). The Vercel front end has not been checked.

The first link of every one of the 113 units was checked against Sefaria's API
on the same day and each resolved to Hebrew text. Deeper references use the same
scheme and were not checked one by one.

**Usage and errors** — Vercel Web Analytics is on for the Vercel project:
`static/index.html` loads `/_vercel/insights/script.js`, which counts page views
with no cookies; the numbers are in the project's Analytics tab on Vercel. The
copy of the page served by Render has no such address, so nothing is counted there.
Uncaught errors in the browser are sent by `static/telemetry.js` to
`POST /api/client-error`, which writes each one to the server log as a
`client error (...)` line (`app/client_errors.py`): search Render's logs for
`client error`. The message is scrubbed first (`scrub`): e-mail addresses, page addresses,
IP addresses, long numbers, long tokens and quoted text that is not a plain name are replaced.

The same file reloads a page that broke as it opened, once. After a deploy a browser can hold the
page of one version and a script of the other, and then the app does not start (`shouldReload`).

## Shared files

shas-radar, helech-va-ruach and ot-va-ot copy some files from one another byte for
byte: the Drive sync (`static/drive-sync.js`), the model picker's logic
(`frontend/src/modelDiscovery.ts`), the rate limiter
(`app/rate_limit.py`) and others. `shared-files.sha256` lists them with their SHA-256.
To change one, make the same change in every app that lists it, then run
`python scripts/check_shared_files.py --write` in each and commit the list with the
change. CI fails a pull request whose shared file no longer matches the list, and
`.github/workflows/shared-files.yml` compares the three apps' lists after every merge
and weekly, failing while a shared change has reached some apps and not others. Files
Dependabot edits (`requirements*.txt`, the workflows) stay off the list, since it bumps
each repository on its own.

## Android app

`mobile/` packages `static/` as an Android app with Capacitor. The page's files are in the app;
the API is still the Render service (`https://helech-va-ruach.onrender.com`), which allows the app's
origin `https://localhost` -- if `ALLOWED_ORIGINS` is set in Render, add it there too.
`mobile/src/native.js` replaces what a WebView lacks: Google sign-in for Drive sync, and the daily
reminder, scheduled with Android so it fires with the app closed (it may be a few minutes late).

The "Android" workflow runs only by hand, from the Actions tab, and builds a debug APK (download the
`helech-va-ruach-debug-apk` artifact). Drive sync needs the signed APK
(`helech-va-ruach-signed-apk`, made on `main` once the `ANDROID_KEYSTORE_B64`, `ANDROID_KEYSTORE_B64_2` and
`ANDROID_KEY_PASSWORD` secrets are set) and an Android OAuth client for `io.github.joka7.helechvaruach` with
the key's SHA-1. The `.ics` reminder file opens Android's share sheet. Downloading results does not work inside the
app yet.

Nothing is published: visitors add the site to the home screen and are not asked to download an APK. The releases
made before that are still on GitHub, and an app installed from them no longer finds a newer one. Android's cloud backup of the app is off.

The app searches the books of `ENABLED_BOOKS` on the phone, with no network: it carries their datasets and
`static/device-search.mjs`, a port of `app/search.py` that `tests/test_device_search.py` compares with the server.
Reading a page (unless it was saved), searching all books at once or inside the reader, the English search and the AI
still need the server.

The website searches a book with no network once the visitor saves it in the settings ("search without internet").

A link to <https://helech-va-ruach.vercel.app> opens the signed app when it is installed (Android App Links):
`static/.well-known/assetlinks.json` holds the signing key's fingerprint, so a new key means a new file.

The same run signs an app bundle for Google Play with the same key, kept as the run's `helech-va-ruach-play-aab` artifact.

```bash
cd mobile && npm ci && npm test && npm run sync   # then ./gradlew assembleDebug in mobile/android
python mobile/scripts/build-icons.py             # after changing static/icons/icon-512.png
```

## Repository layout

The full annotated tree is [`docs/STRUCTURE.md`](docs/STRUCTURE.md) — generated
from the repository and checked in CI. Design: [`docs/HLD.md`](docs/HLD.md) and
[`docs/LLD.md`](docs/LLD.md).

<!-- BEGIN GENERATED TREE (depth=1 entries=all) -->
```text
helech-va-ruach/
├── .github/
├── app/
├── data/
├── docs/
├── frontend/
├── mobile/
├── scripts/
├── static/
├── tests/
├── .env.example
├── .gitignore
├── .gitmodules
├── AGENTS.md
├── CLAUDE.md
├── Dockerfile
├── GEMINI.md
├── LICENSE
├── README.md             # הלך ורוח (Helech va-Ruach) — search and study halakhah, mussar and Jewish thought
├── SECURITY.md
├── ai-config.toml
├── pyproject.toml
├── pytest.ini
├── render.yaml
├── requirements-dev.txt
├── requirements.txt
├── shared-files.sha256
└── vercel.json
```
<!-- END GENERATED TREE -->

## License

Code: see [LICENSE](LICENSE). Texts: each book's own license, above.
