<img src="static/icons/icon-192.png" alt="" width="88">

# הלך ורוח (Helech va-Ruach) — search halakhah, mussar and Jewish thought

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

Search over three starter books, one per group. The section reader, the
commentaries beside a section, the study-cycle calendar and the larger books
(Mishneh Torah, Tur, Shulchan Arukh, Arukh HaShulchan, and more mussar and
thought) are planned and **not built yet**.

| Group | Book (id) | Cited as | License | Words |
| --- | --- | --- | --- | --- |
| הלכה | Kitzur Shulchan Arukh (`kitzur-shulchan-arukh`) | `קיצור שלחן ערוך ה:י` (siman:seif) | Public Domain | 164,986 |
| מוסר | Mesillat Yesharim (`mesillat-yesharim`) | `מסילת ישרים, הקדמה מ״ג`, chapter:section for the body | Public Domain | 31,879 |
| מחשבת ישראל | Kuzari (`kuzari`) | `הכוזרי א:ג` (maamar:section) | CC-BY-SA (credit required, share-alike) | 47,703 |

The texts come from [Sefaria's public export](https://github.com/Sefaria/Sefaria-Export).
Licenses are Sefaria's own version records; the footer credits the selected book
with its text source and license.

## Quick start

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000>. The datasets are already in `data/`, and running
the app needs no Node. `ENABLED_BOOKS` (comma-separated ids, see `render.yaml`)
chooses which books are served; unset means only the default,
`kitzur-shulchan-arukh`.

```bash
pip install -r requirements-dev.txt ruff mypy pytest-cov
ruff check . && mypy app && pytest --cov=app --cov-fail-under=95
```

## How a book is packaged

`scripts/build_dataset.py` is a **build-time** tool. For one book it fetches a
Hebrew version from Sefaria's export, checks the version's license against the
book's allowed list (and stops if it is not on it), strips Sefaria's markup and
footnotes, and writes `data/<book>.json.gz`.

```bash
python scripts/build_dataset.py --book kuzari
```

A text with named parts is split into one **unit** per leaf of its schema tree:
Mesillat Yesharim becomes "מסילת ישרים, הקדמה" and "מסילת ישרים", each with its
own Sefaria title and citation scheme (`section`, `chapter` or
`chapter-segment`, by how deep the numbering is). The datasets are read and
indexed on first use, then held in memory. See [`docs/LLD.md`](docs/LLD.md).

## Matching

- **Exact**: the query, normalized, equals the word.
- **With an attached prefix**: the word *ends with* the query, so `שבת` also
  finds `בשבת` and `לשבת`.
- **Exact phrase**: several words match that consecutive sequence; the first
  word also gets the attached-prefix treatment.

A comma or semicolon separates up to five independent queries. Niqqud is
ignored when matching and kept when displaying. An abbreviation's geresh or
gershayim stays inside the word, so `רמב״ם`, `רמב"ם` and `רמבם` find the same
text. `GET /api/proximity` finds two words within N tokens of each other.

## API

```http
GET  /api/health
GET  /api/books                          -- enabled books, their group, license and source
GET  /api/units?book=kuzari              -- a book's units, for the filter picker
GET  /api/search?q=שבת,ברכה&book=kitzur-shulchan-arukh&unit=...&before=5&after=5&limit=50&offset=0
GET  /api/proximity?a=שבת&b=מלאכה&within=6&book=...
POST /api/analyze/prompt                 -- the AI prompt, for the browser to send with the visitor's own key
```

Errors come back as `{"error": "…", "code": "…"}` (`empty`, `too_many`,
`invalid_query`, `unknown_book`).

## AI connections (optional)

"Find connections between results" builds a prompt from the results the visitor
ticked (`app/ai.py`); the **browser** sends it to the AI vendor with the
visitor's own key (`frontend/src/browserAi.ts`). The server never calls a model
and never holds a key; a key lives only in that browser's `localStorage`
(`helech-va-ruach:ai-config`). Without a key the app offers "ask an external AI"
links instead.

The AI settings dialog is a small React island in [`frontend/`](frontend/)
whose only output is `static/vendor/model-picker/`, committed like any other
asset (`cd frontend && npm ci && npm run build`). The rest of `static/` has no
build step, and CI fails if the committed bundle differs from a fresh build.

## Deploying

`render.yaml` describes a Render web service (the API and the UI) and
`vercel.json` a Vercel front end that proxies `/api/*` to it. The service and
project names there are `helech-va-ruach`; nothing has been deployed yet. Memory
for these three books has not been measured on a deployed server.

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
├── scripts/
├── static/
├── tests/
├── .gitignore
├── .gitmodules
├── AGENTS.md
├── CLAUDE.md
├── Dockerfile
├── GEMINI.md
├── LICENSE
├── README.md             # הלך ורוח (Helech va-Ruach) — search halakhah, mussar and Jewish thought
├── SECURITY.md
├── ai-config.toml
├── pyproject.toml
├── pytest.ini
├── render.yaml
├── requirements-dev.txt
├── requirements.txt
└── vercel.json
```
<!-- END GENERATED TREE -->

## License

Code: see [LICENSE](LICENSE). Texts: each book's own license, above.
