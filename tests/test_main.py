"""Tests for the reading routes in app/main.py, against the committed archives."""

from typing import ClassVar

import pytest
from fastapi.testclient import TestClient

import app.main as main
from app.hebrew import words
from app.main import app, library
from app.memory_guard import MemoryPressureError
from app.read_search import MAX_OFFSET as READ_MAX_OFFSET

client = TestClient(app)
TOKEN = "t" * 32
OPERATOR = {"Authorization": f"Bearer {TOKEN}"}
KITZUR = {"book": "kitzur-shulchan-arukh", "unit": "קיצור שלחן ערוך"}


class TestLibrary:
    def test_lists_every_readable_book_with_its_group_and_whether_it_is_searchable(self):
        books = client.get("/api/library").json()["books"]
        by_id = {book["id"]: book for book in books}
        assert by_id["kitzur-shulchan-arukh"]["group"] == {
            "id": "halakha",
            "he": "הלכה",
            "en": "Halakhah",
        }
        assert by_id["kitzur-shulchan-arukh"]["searchable"] is True
        assert by_id["mishneh-torah"]["units"] == 88


class TestReadUnits:
    def test_gives_each_unit_with_its_pages(self):
        units = client.get("/api/read/units", params={"book": "mesillat-yesharim"}).json()["units"]
        assert [(u["he"], u["pageKind"]) for u in units] == [
            ("מסילת ישרים, הקדמה", "block"),
            ("מסילת ישרים", "chapter"),
        ]
        assert units[1]["pages"][0] == 1

    def test_an_unknown_book_is_a_400_with_a_stable_code(self):
        response = client.get("/api/read/units", params={"book": "nope"})
        assert (response.status_code, response.json()["code"]) == (400, "unknown_book")


class TestReadTranslation:
    @pytest.mark.parametrize(
        ("params", "translated"),
        [
            ({**KITZUR, "page": 5}, True),  # Kitzur Shulchan Arukh has an English translation
            ({"book": "mesillat-yesharim", "unit": "מסילת ישרים", "page": 1}, True),
            ({"book": "tur", "unit": "טור, אורח חיים", "page": 1}, False),  # a book without one
        ],
    )
    def test_gives_a_pages_english_sections_by_ref_or_none(self, params, translated):
        body = client.get("/api/read/translation", params=params).json()
        assert bool(body["sections"]) is translated
        if translated:
            assert body["license"]
            assert body["sections"][0]["ref"][0] == params["page"]

    def test_an_unknown_book_or_unit_is_a_400_with_a_stable_code(self):
        unit = {"book": "kitzur-shulchan-arukh", "unit": "nope", "page": 1}
        unknown_book = {"book": "nope", "unit": "x", "page": 1}
        for params, code in [(unknown_book, "unknown_book"), (unit, "unknown_unit")]:
            response = client.get("/api/read/translation", params=params)
            assert (response.status_code, response.json()["code"]) == (400, code)


class TestRead:
    def test_gives_a_page_with_its_citation_and_neighbours(self):
        body = client.get("/api/read", params={**KITZUR, "page": 5}).json()
        assert body["citation"] == "קיצור שלחן ערוך ה"
        assert body["sefariaUrl"] == "https://www.sefaria.org/Kitzur_Shulchan_Arukh.5"
        assert body["prev"]["page"] == 4
        assert body["next"]["page"] == 6
        assert body["sections"][0]["label"] == "א"

    def test_the_end_of_an_introduction_leads_into_the_body(self):
        body = client.get(
            "/api/read",
            params={"book": "mesillat-yesharim", "unit": "מסילת ישרים, הקדמה", "page": 2},
        ).json()
        assert body["next"] == {"unit": "מסילת ישרים", "page": 1}

    @pytest.mark.parametrize(
        ("params", "code"),
        [
            ({"book": "nope", "unit": "x", "page": 1}, "unknown_book"),
            ({**KITZUR, "unit": "אין", "page": 1}, "unknown_unit"),
            ({**KITZUR, "page": 9999}, "page_not_found"),
        ],
    )
    def test_what_it_cannot_find_is_a_400_with_a_stable_code(self, params, code):
        response = client.get("/api/read", params=params)
        assert (response.status_code, response.json()["code"]) == (400, code)

    @pytest.mark.parametrize("page", [0, -1, 70000, "x"])
    def test_a_malformed_page_is_rejected(self, page):
        assert client.get("/api/read", params={**KITZUR, "page": page}).status_code == 422


class TestDailyCycles:
    def test_lists_each_cycle_with_the_dates_it_has_readings_for(self):
        cycles = {c["id"]: c for c in client.get("/api/daily/cycles").json()["cycles"]}
        assert len(cycles) == 9
        assert cycles["rambam-1"]["books"] == ["mishneh-torah"]
        assert cycles["rambam-1"]["firstDay"] == "2025-01-01"
        # Dirshu's cycle ends before the export does.
        assert cycles["dirshu-daf-halacha"]["lastDay"] < cycles["rambam-1"]["lastDay"]


class TestDaily:
    def test_gives_a_days_reading_as_pages_the_reader_can_open(self):
        body = client.get("/api/daily", params={"cycle": "rambam-1", "date": "2026-11-30"}).json()
        assert body["date"] == "2026-11-30"
        (portion,) = body["portions"]
        assert portion == {
            "labelHe": "משנה תורה, הלכות שחיטה ג",
            "labelEn": "Mishneh Torah, Ritual Slaughter 3",
            "book": "mishneh-torah",
            "unit": "משנה תורה, הלכות שחיטה",
            "page": 3,
            "available": True,
            "sefariaUrl": "https://www.sefaria.org/Mishneh_Torah,_Ritual_Slaughter.3",
        }

    def test_what_it_names_can_be_read(self):
        portion = client.get(
            "/api/daily", params={"cycle": "kitzur-shulchan-arukh", "date": "2026-11-30"}
        ).json()["portions"][0]
        page = client.get(
            "/api/read",
            params={"book": portion["book"], "unit": portion["unit"], "page": portion["page"]},
        )
        assert page.status_code == 200

    @pytest.mark.parametrize(
        ("params", "code"),
        [
            ({"cycle": "nope", "date": "2026-11-30"}, "unknown_cycle"),
            ({"cycle": "rambam-1", "date": "1999-01-01"}, "no_reading"),
            ({"cycle": "dirshu-daf-halacha", "date": "2030-01-01"}, "no_reading"),
        ],
    )
    def test_what_it_cannot_answer_is_a_400_with_a_stable_code(self, params, code):
        response = client.get("/api/daily", params=params)
        assert (response.status_code, response.json()["code"]) == (400, code)

    @pytest.mark.parametrize("day", ["tomorrow", "2026-13-01", "30-11-2026"])
    def test_a_malformed_date_is_rejected(self, day):
        response = client.get("/api/daily", params={"cycle": "rambam-1", "date": day})
        assert response.status_code == 422


MT = {"book": "mishneh-torah", "unit": "משנה תורה, הלכות יסודי התורה", "page": 1}


class TestCommentary:
    def test_a_page_lists_the_commentaries_that_are_on_its_unit_in_catalog_order(self):
        body = client.get("/api/read", params=MT).json()
        # Maggid Mishneh covers 26 of the 88 books, and not this one.
        assert [c["id"] for c in body["commentaries"]] == [
            "kessef-mishneh",
            "hasagot-haraavad",
            "lechem-mishneh",
            "migdal-oz",
            "mishneh-lamelech",
            "ohr-sameach",
            "kiryat-sefer",
        ]

    def test_a_unit_with_maggid_mishneh_lists_it_first(self):
        body = client.get(
            "/api/read", params={"book": "mishneh-torah", "unit": "משנה תורה, הלכות שבת", "page": 1}
        ).json()
        assert body["commentaries"][0]["id"] == "maggid-mishneh"

    def test_a_book_nothing_comments_on_lists_none(self):
        body = client.get("/api/read", params={**KITZUR, "page": 5}).json()
        assert body["commentaries"] == []

    def test_gives_a_commentary_under_the_sections_of_the_page(self):
        body = client.get(
            "/api/read/commentary", params={**MT, "commentary": "kessef-mishneh"}
        ).json()
        assert body["commentary"]["id"] == "kessef-mishneh"
        assert body["bySection"]  # keyed by the halacha the comment is on
        key, comments = next(iter(body["bySection"].items()))
        assert key.isdigit()
        assert comments[0]["label"] == "א"
        assert body["commentary"]["license"]

    def test_the_sections_a_commentary_names_are_sections_of_the_page(self):
        page = client.get("/api/read", params=MT).json()
        halachot = {str(section["ref"][1]) for section in page["sections"]}
        commentary = client.get(
            "/api/read/commentary", params={**MT, "commentary": "kessef-mishneh"}
        ).json()
        assert set(commentary["bySection"]) <= halachot

    @pytest.mark.parametrize(
        ("params", "code"),
        [
            ({**MT, "commentary": "nope"}, "unknown_commentary"),
            ({**MT, "commentary": "mishneh-torah"}, "unknown_commentary"),
            ({**MT, "book": "nope", "commentary": "kessef-mishneh"}, "unknown_book"),
            ({**MT, "unit": "אין", "commentary": "kessef-mishneh"}, "unknown_unit"),
            ({**MT, "page": 999, "commentary": "kessef-mishneh"}, "page_not_found"),
        ],
    )
    def test_what_it_cannot_answer_is_a_400_with_a_stable_code(self, params, code):
        response = client.get("/api/read/commentary", params=params)
        assert (response.status_code, response.json()["code"]) == (400, code)

    def test_a_chapter_the_commentary_does_not_reach_is_empty_not_an_error(self):
        from app.main import read_store

        # Find a chapter of a unit that the commentary comments on but does not reach.
        for found, unit_index in read_store.commentaries_for(
            "mishneh-torah", "Mishneh Torah, Sabbath"
        ):
            commentary_pages = set(found.units[unit_index].pages)
            base = next(
                u
                for u in read_store.book("mishneh-torah").units
                if u.en == "Mishneh Torah, Sabbath"
            )
            missing = [page for page in base.pages if page not in commentary_pages]
            if missing:
                body = client.get(
                    "/api/read/commentary",
                    params={
                        "book": "mishneh-torah",
                        "unit": base.he,
                        "page": missing[0],
                        "commentary": found.id,
                    },
                ).json()
                assert body["bySection"] == {} and body["unaligned"] == []
                return
        pytest.skip("every commentary reaches every chapter of Sabbath")


SA_OC = {"book": "shulchan-arukh", "unit": "שולחן ערוך, אורח חיים", "page": 1}


class TestMishnahBerurahUnderTheShulchanArukh:
    @pytest.mark.parametrize(
        ("unit", "commentaries"),
        [
            (
                "שולחן ערוך, אורח חיים",
                "mishnah-berurah magen-avraham turei-zahav beer-hagolah baer-hetev"
                " shaarei-teshuvah-sa ateret-zekenim chok-yaakov eshel-avraham biur-halacha"
                " beur-hagra kaf-hachayim rabbi-akiva-eiger-sa chatam-sofer-sa"
                " chokhmat-shlomo-sa eliyah-rabbah dagul-merevava levushei-serad netiv-chayim"
                " yad-ephraim",
            ),
            (
                "שולחן ערוך, יורה דעה",
                "turei-zahav beer-hagolah baer-hetev beur-hagra kaf-hachayim shakh"
                " pitchei-teshuva kereti peleti torat-hashlamim rabbi-akiva-eiger-sa"
                " yad-ephraim yad-avraham tiferet-yisrael-yd mateh-yehonatan",
            ),
            (
                "שולחן ערוך, אבן העזר",
                "turei-zahav beer-hagolah baer-hetev beur-hagra pitchei-teshuva beit-shmuel"
                " chelkat-mechokek rabbi-akiva-eiger-sa chokhmat-shlomo-sa beit-meir"
                " ezer-mikodesh",
            ),
            (
                "שולחן ערוך, חושן משפט",
                "turei-zahav beer-hagolah baer-hetev beur-hagra shakh pitchei-teshuva"
                " meirat-einayim urim tumim netivot-hidushim netivot-beurim ketzot-hachoshen"
                " rabbi-akiva-eiger-sa chatam-sofer-sa chokhmat-shlomo-sa"
                " haggahot-imrei-barukh kessef-hakodashim",
            ),
        ],
    )
    def test_each_part_lists_the_commentaries_that_cover_it_in_catalog_order(
        self, unit, commentaries
    ):
        body = client.get("/api/read", params={**SA_OC, "unit": unit}).json()
        assert [c["id"] for c in body["commentaries"]] == commentaries.split()

    def test_a_commentary_numbered_by_siman_only_is_shown_whole_at_the_top(self):
        body = client.get(
            "/api/read/commentary", params={**SA_OC, "commentary": "rabbi-akiva-eiger-sa"}
        ).json()
        assert body["bySection"] == {} and len(body["unaligned"]) > 0

    def test_the_tur_has_its_five_commentaries_whole_under_the_one_section_of_a_siman(self):
        params = {"book": "tur", "unit": "טור, אורח חיים", "page": 1}
        assert [c["id"] for c in client.get("/api/read", params=params).json()["commentaries"]] == [
            "beit-yosef",
            "darkhei-moshe",
            "bach",
            "drisha",
            "prisha",
        ]
        body = client.get("/api/read/commentary", params={**params, "commentary": "bach"}).json()
        assert list(body["bySection"]) == ["1"] and body["unaligned"] == []
        assert [c["label"] for c in body["bySection"]["1"]][:3] == ["א", "ב", "ג"]

    @pytest.mark.parametrize(
        ("commentary", "seifim"),
        [
            ("magen-avraham", ["1", "2", "3", "4", "5", "6", "7", "9"]),  # by marker
            ("turei-zahav", ["1", "4", "5", "6", "7", "8"]),  # by marker, a number only
            ("biur-halacha", ["1", "5"]),  # by number: (siman, seif, n)
            ("beur-hagra", ["1", "2", "3", "4", "5", "6", "7", "8", "9"]),  # by number
        ],
    )
    def test_each_goes_under_the_seifim_it_is_on_in_siman_one(self, commentary, seifim):
        body = client.get("/api/read/commentary", params={**SA_OC, "commentary": commentary}).json()
        assert list(body["bySection"]) == seifim
        assert body["unaligned"] == []

    def test_the_kaf_hachayim_goes_under_the_seif_its_tag_names(self):
        body = client.get(
            "/api/read/commentary",
            params={**SA_OC, "unit": "שולחן ערוך, יורה דעה", "commentary": "kaf-hachayim"},
        ).json()
        # Siman 1: comments 1-78 are on seif 1, and the 79th starts seif 2.
        assert [c["label"] for c in body["bySection"]["1"]][:2] == ["א", "ב"]
        assert body["bySection"]["2"][0]["label"] == "ע״ט"
        assert not body["bySection"]["1"][0]["text"].startswith("[")

    def test_a_part_whose_text_has_no_markers_for_a_commentary_shows_it_all_apart(self):
        # The Shulchan Arukh's Choshen Mishpat has no Turei Zahav markers.
        body = client.get(
            "/api/read/commentary",
            params={**SA_OC, "unit": "שולחן ערוך, חושן משפט", "commentary": "turei-zahav"},
        ).json()
        assert body["bySection"] == {}
        assert len(body["unaligned"]) > 10

    def test_the_comments_go_under_the_seif_their_marker_is_in(self):
        body = client.get(
            "/api/read/commentary", params={**SA_OC, "commentary": "mishnah-berurah"}
        ).json()
        # In siman 1, seif 1 carries comments 1-8 and seif 2 none.
        assert [c["label"] for c in body["bySection"]["1"]][:3] == ["א", "ב", "ג"]
        assert len(body["bySection"]["1"]) == 8
        assert "2" not in body["bySection"]
        assert body["commentary"]["license"] == "unknown"  # simanim 1-186 are from that version

    def test_nearly_every_comment_finds_its_seif(self):
        # Over all 697 simanim 78 of 17,381 comments do not (0.45%), 67 of them in siman 36, whose
        # numbering the markers do not follow. This range has none of that kind.
        total = unaligned = 0
        for page in range(100, 300):
            body = client.get(
                "/api/read/commentary",
                params={**SA_OC, "page": page, "commentary": "mishnah-berurah"},
            ).json()
            total += sum(len(items) for items in body["bySection"].values()) + len(
                body["unaligned"]
            )
            unaligned += len(body["unaligned"])
        assert total > 2000
        assert unaligned / total < 0.01

    def test_a_comment_no_marker_names_is_shown_apart_with_its_number(self):
        body = client.get(
            "/api/read/commentary",
            params={**SA_OC, "page": 36, "commentary": "mishnah-berurah"},
        ).json()
        assert body["unaligned"]
        assert all(item["label"] and item["text"] for item in body["unaligned"])

    def test_the_mishnah_berurah_is_on_orach_chayim_only(self):
        body = client.get(
            "/api/read",
            params={**SA_OC, "unit": "שולחן ערוך, יורה דעה"},
        ).json()
        assert "mishnah-berurah" not in {c["id"] for c in body["commentaries"]}


class TestReadSearch:
    PARAMS: ClassVar[dict[str, str]] = {"book": "mesillat-yesharim", "q": "זהירות"}

    def test_finds_a_word_in_a_book_with_where_it_is(self):
        body = client.get("/api/read/search", params=self.PARAMS).json()
        first = body["results"][0]
        assert words(first["match"])[-1].endswith("זהירות")
        assert first["unit"]["he"] == "מסילת ישרים, הקדמה"
        assert first["citation"] == "מסילת ישרים, הקדמה מ״ב"
        assert first["page"] == 1

    def test_pages_through_the_hits(self):
        first = client.get(
            "/api/read/search", params={**self.PARAMS, "q": "אדם", "limit": 2}
        ).json()
        second = client.get(
            "/api/read/search", params={**self.PARAMS, "q": "אדם", "limit": 2, "offset": 2}
        ).json()
        assert len(first["results"]) == 2 and first["more"] is True
        assert first["results"][0] != second["results"][0]

    def test_a_unit_can_be_searched_alone(self):
        units = client.get("/api/read/units", params={"book": "mesillat-yesharim"}).json()["units"]
        body = client.get(
            "/api/read/search", params={**self.PARAMS, "unit": units[-1]["he"]}
        ).json()
        assert {hit["unit"]["he"] for hit in body["results"]} <= {units[-1]["he"]}

    @pytest.mark.parametrize(
        ("params", "code"),
        [
            ({"book": "mesillat-yesharim", "q": "abc"}, "invalid_query"),
            ({"book": "nope", "q": "אדם"}, "unknown_book"),
            ({"book": "mesillat-yesharim", "q": "אדם", "unit": "nope"}, "unknown_unit"),
        ],
    )
    def test_a_bad_request_is_a_400_with_a_code(self, params, code):
        response = client.get("/api/read/search", params=params)
        assert (response.status_code, response.json()["code"]) == (400, code)

    def test_an_offset_past_the_deepest_page_is_refused(self):
        params = {**self.PARAMS, "offset": READ_MAX_OFFSET + 1}
        assert client.get("/api/read/search", params=params).status_code == 422


class TestDailyMonth:
    def test_gives_each_day_of_a_month_with_the_first_portions_label(self):
        body = client.get(
            "/api/daily/month", params={"cycle": "rambam-1", "month": "2026-11"}
        ).json()
        assert [day["date"] for day in body["days"]][:2] == ["2026-11-01", "2026-11-02"]
        assert len(body["days"]) == 30
        assert body["days"][29]["labelHe"] and body["days"][29]["labelEn"]

    @pytest.mark.parametrize(
        ("params", "status", "code"),
        [
            ({"cycle": "nope", "month": "2026-11"}, 400, "unknown_cycle"),
            ({"cycle": "rambam-1", "month": "2026-13"}, 422, "invalid_month"),
            ({"cycle": "rambam-1", "month": "nov"}, 422, "invalid_month"),
        ],
    )
    def test_a_bad_request_is_refused_with_a_code(self, params, status, code):
        response = client.get("/api/daily/month", params=params)
        assert (response.status_code, response.json()["code"]) == (status, code)


class TestSearchAll:
    QUERY: ClassVar[dict[str, str]] = {"q": "זהירות"}

    def test_searches_the_books_already_loaded_and_says_how_many_are_still_loading(self):
        client.get("/api/search", params={"q": "זהירות", "book": "mesillat-yesharim", "limit": 1})
        body = client.get("/api/search/all", params=self.QUERY).json()
        found = {book["id"]: book for book in body["books"]}
        assert found["mesillat-yesharim"]["total"] > 0
        assert len(found["mesillat-yesharim"]["results"]) <= 3
        total = len(client.get("/api/books").json()["books"])
        assert body["searched"] + body["pending"] + len(body["failed"]) == total

    def test_the_books_still_loading_are_found_by_a_later_search(self):
        client.get("/api/search/all", params=self.QUERY)  # starts the background loading
        assert library.wait_for_background(timeout=600)
        body = client.get("/api/search/all", params=self.QUERY).json()
        assert body["pending"] == 0 and body["failed"] == []
        assert body["searched"] == len(client.get("/api/books").json()["books"])

    def test_a_book_that_could_not_load_is_named_and_not_counted_as_pending(self, monkeypatch):
        is_loaded = library.is_loaded
        monkeypatch.setattr(library, "failed", lambda: ["kuzari"])
        monkeypatch.setattr(
            library, "is_loaded", lambda book_id: book_id != "kuzari" and is_loaded(book_id)
        )
        body = client.get("/api/search/all", params=self.QUERY).json()
        assert body["failed"] == ["kuzari"]
        assert "kuzari" not in [book["id"] for book in body["books"]]

    def test_a_hit_says_which_page_of_the_reader_it_is_on(self):
        client.get("/api/search", params={"q": "זהירות", "book": "mesillat-yesharim", "limit": 1})
        body = client.get("/api/search/all", params=self.QUERY).json()
        hit = next(b for b in body["books"] if b["id"] == "mesillat-yesharim")["results"][0]
        page = client.get(
            "/api/read",
            params={"book": "mesillat-yesharim", "unit": hit["unit"]["he"], "page": hit["page"]},
        )
        assert page.status_code == 200
        assert hit["ref"] in [s["ref"] for s in page.json()["sections"]]

    def test_a_query_without_hebrew_is_a_400(self):
        response = client.get("/api/search/all", params={"q": "abc"})
        assert (response.status_code, response.json()["code"]) == (400, "invalid_query")


class TestLibraryPeriods:
    def test_every_book_says_the_period_it_was_written_in(self):
        books = client.get("/api/library").json()["books"]
        from app.books import PERIODS

        assert {book["period"] for book in books} <= set(PERIODS)
        assert next(b for b in books if b["id"] == "kuzari")["period"] == "rishonim"


class TestMemoryHealth:
    def test_reports_resident_memory_limits_and_loaded_books_without_loading_any(self, monkeypatch):
        monkeypatch.setattr(main, "operator_token", TOKEN)
        before = library.loaded_ids()

        body = client.get("/api/health/memory", headers=OPERATOR).json()

        assert body["hardLimitMb"] > body["softLimitMb"] > 0
        assert set(body) >= {"rssMb", "loadedBooks", "cache", "refusedLoads", "forcedEvictions"}
        assert library.loaded_ids() == before

    @pytest.mark.parametrize(
        ("configured", "headers"),
        [
            (None, {}),
            (None, OPERATOR),
            (TOKEN, {}),
            (TOKEN, {"Authorization": "Bearer " + "x" * 32}),
        ],
    )
    def test_anyone_but_the_operator_gets_no_memory_figures(self, monkeypatch, configured, headers):
        monkeypatch.setattr(main, "operator_token", configured)

        health = client.get("/api/health", headers=headers)
        memory = client.get("/api/health/memory", headers=headers)

        assert health.status_code == 200
        assert "memory" not in health.json()
        assert (memory.status_code, memory.json()) == (404, {"error": "Not Found", "code": None})

    def test_a_load_the_guard_refuses_is_a_503_with_a_retry_hint(self, monkeypatch):
        def refuse(book_id):
            raise MemoryPressureError("no room")

        monkeypatch.setattr(library, "corpus", refuse)

        response = client.get("/api/search", params={"q": "זהירות", "book": "kuzari"})

        assert response.status_code == 503
        assert response.headers["Retry-After"] == "30"
        assert response.json()["code"] == "memory"
