"""Tests for the corpus, matching logic, and API -- against the real
committed corpus rather than a fixture, the same way פסוק לשם's tests do.
"""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main
from app.books import DEFAULT_BOOK
from app.main import SECURITY_HEADERS, app, library
from app.rate_limit import RateLimitConfig, RateLimiter
from app.search import (
    Query,
    find_exact_word,
    find_phrase,
    find_phrase_with_prefix,
    find_proximity,
    find_with_prefix,
    search,
)


@pytest.fixture(scope="session")
def corpus():
    return library.corpus(DEFAULT_BOOK)


@pytest.fixture(scope="session")
def client():
    return TestClient(app)


class TestCorpus:
    def test_the_work_is_one_unit_titled_as_itself(self, corpus):
        assert [t.en for t in corpus.units] == ["Kitzur Shulchan Arukh"]

    def test_word_count_matches_the_committed_dataset(self, corpus):
        assert 150_000 < len(corpus) < 200_000

    def test_the_book_opens_at_siman_one(self, corpus):
        kitzur = corpus.units[0]
        assert kitzur.citation(0) == "קיצור שלחן ערוך א:א"
        assert kitzur.citation_en(0) == "Kitzur Shulchan Arukh 1:1"

    def test_the_book_ends_at_siman_221(self, corpus):
        kitzur = corpus.units[0]
        assert kitzur.ref_at(len(kitzur) - 1)[0] == 221


class TestTokenization:
    """The niqqud-fragmentation bug, guarded against regressing."""

    def test_a_vocalized_word_is_one_token(self, corpus):
        kitzur = corpus.units[0]
        assert kitzur.tokens[0] == "שויתי"
        assert any(0x05B0 <= ord(ch) <= 0x05C7 for ch in kitzur.tokens_raw[0])

    def test_normalized_form_has_no_niqqud(self, corpus):
        kitzur = corpus.units[0]
        assert not any(0x05B0 <= ord(ch) <= 0x05C7 for ch in kitzur.tokens[0])


class TestPrefixLetters:
    def test_only_attached_prefix_letters_make_a_prefix_match(self, corpus):
        """מחשבת and נחשבת end with שבת but are other words."""
        found = {m.unit.tokens[m.start] for m in find_with_prefix(corpus, "שבת")}

        assert found
        assert all(set(word[: -len("שבת")]) <= set("והבכלמשד") for word in found)


class TestFindExactWord:
    def test_a_common_word_has_a_plausible_count(self, corpus):
        assert len(find_exact_word(corpus, "שבת")) > 300

    def test_unknown_word_has_no_matches(self, corpus):
        assert find_exact_word(corpus, "זזזזזזז") == []


class TestFindWithPrefix:
    def test_attached_prefixes_are_found(self, corpus):
        found_words = {m.unit.tokens[m.start] for m in find_with_prefix(corpus, "שבת")}
        assert {"לשבת", "בשבת", "ושבת"} <= found_words

    def test_exact_matches_are_excluded(self, corpus):
        """The two tiers never overlap: an exact hit isn't also a prefix hit."""
        matches = find_with_prefix(corpus, "שבת")
        assert all(m.unit.tokens[m.start] != "שבת" for m in matches)

    def test_a_word_that_merely_starts_with_the_query_is_not_matched(self, corpus):
        found_words = {m.unit.tokens[m.start] for m in find_with_prefix(corpus, "שבת")}
        assert "שבתות" not in found_words


class TestPointedQuery:
    """A word typed with niqqud finds only that vocalization; the rest find any."""

    @pytest.mark.parametrize(
        ("query", "total"),
        [
            ("שויתי", 1),  # no niqqud: any vocalization
            ("שִׁוִיתִי", 1),  # the printed form
            ("שֻׁוִיתִי", 0),  # a vowel the text never has
            ("שִׁוִיתִי ה' לנגדי", 1),  # only some words pointed
            ("שִׁוִיתִי ה' לֶנֶגְדִּי", 0),  # the last word pointed wrongly
        ],
    )
    def test_total_depends_on_the_vowels_typed(self, corpus, query, total):
        result = search(corpus, [Query.parse(query)])
        assert result["groups"][0]["total"] == total

    def test_vowel_order_on_a_letter_does_not_matter(self):
        dagesh_first = Query.parse("בּ\u05b8")
        vowel_first = Query.parse("ב\u05b8\u05bc")
        assert dagesh_first.pointed == vowel_first.pointed

    def test_unpointed_words_carry_no_pointing(self):
        assert Query.parse("אמר רבי").pointed == (None, None)


class TestFindPhrase:
    def test_exact_phrase_matches_consecutive_words_only(self, corpus):
        matches = find_phrase(corpus, ("בית", "הכנסת"))
        assert len(matches) > 10
        for m in matches:
            assert m.unit.tokens[m.start : m.start + 2] == ["בית", "הכנסת"]

    def test_phrase_length_is_reported(self, corpus):
        assert find_phrase(corpus, ("בית", "הכנסת"))[0].length == 2


class TestFindPhraseWithPrefix:
    """Only the phrase's *first* word gets the attached-prefix treatment --
    every word after it still has to match exactly."""

    def test_prefixed_first_word_is_found(self, corpus):
        matches = find_phrase_with_prefix(corpus, ("בית", "הכנסת"))
        assert len(matches) > 100
        assert "לבית" in {m.unit.tokens[m.start] for m in matches}

    def test_second_word_still_must_match_exactly(self, corpus):
        for m in find_phrase_with_prefix(corpus, ("בית", "הכנסת")):
            assert m.unit.tokens[m.start + 1] == "הכנסת"

    def test_exact_first_word_is_excluded(self, corpus):
        matches = find_phrase_with_prefix(corpus, ("בית", "הכנסת"))
        assert all(m.unit.tokens[m.start] != "בית" for m in matches)

    def test_kind_is_with_prefix(self, corpus):
        matches = find_phrase_with_prefix(corpus, ("בית", "הכנסת"))
        assert all(m.kind == "withPrefix" for m in matches)


class TestProximity:
    def test_within_distance_finds_pairs(self, corpus):
        total, pairs = find_proximity(corpus, "שבת", "מלאכה", within=6, limit=50)
        assert total > 0
        for pair in pairs:
            assert abs(pair["posA"] - pair["posB"]) <= 6

    def test_tighter_distance_finds_fewer_pairs(self, corpus):
        loose, _ = find_proximity(corpus, "שבת", "מלאכה", within=20, limit=1)
        tight, _ = find_proximity(corpus, "שבת", "מלאכה", within=2, limit=1)
        assert tight <= loose

    def test_limit_caps_the_pairs_built_but_not_the_total(self, corpus):
        total, pairs = find_proximity(corpus, "שבת", "מלאכה", within=20, limit=1)
        assert len(pairs) == 1
        assert total > 1


class TestKwicContext:
    def test_context_window_respects_before_after_counts(self, corpus):
        query = Query.parse("שבת")
        result = search(corpus, [query], before=3, after=7)
        group = result["groups"][0]
        for r in group["results"][:10]:
            assert len(r["before"].split()) <= 3
            assert len(r["after"].split()) <= 7

    def test_full_paragraph_contains_the_match(self, corpus):
        query = Query.parse("שבת")
        result = search(corpus, [query], before=5, after=5, limit=5)
        for r in result["groups"][0]["results"]:
            assert r["match"] in r["fullParagraph"]

    def test_citation_and_link_are_present(self, corpus):
        query = Query.parse("שבת")
        result = search(corpus, [query], limit=1)
        r = result["groups"][0]["results"][0]
        assert r["citation"].startswith(r["unit"]["he"])
        assert r["sefariaUrl"].startswith("https://www.sefaria.org/")


class TestPagination:
    """A group's own "show more": offset walks the same deterministic match
    order, so paging through it never skips or repeats a result."""

    def test_offset_skips_the_first_page_without_gaps_or_repeats(self, corpus):
        # Two pages fetched separately must line up exactly with one fetch
        # covering both -- proof that offset neither skips nor repeats a
        # match, not just that the two pages happen to look different.
        query = Query.parse("שבת")
        first_page = search(corpus, [query], limit=20)["groups"][0]["results"]
        second_page = search(corpus, [query], limit=20, offset=20)["groups"][0]["results"]
        whole = search(corpus, [query], limit=40)["groups"][0]["results"]
        assert whole == first_page + second_page

    def test_total_is_unaffected_by_offset(self, corpus):
        query = Query.parse("שבת")
        total_at_zero = search(corpus, [query], offset=0)["groups"][0]["total"]
        total_at_offset = search(corpus, [query], offset=1000)["groups"][0]["total"]
        assert total_at_zero == total_at_offset

    def test_offset_past_the_end_returns_no_results(self, corpus):
        query = Query.parse("שבת")
        group = search(corpus, [query], offset=10_000_000)["groups"][0]
        assert group["results"] == []
        assert group["total"] > 0

    def test_negative_offset_is_clamped_to_zero(self, corpus):
        query = Query.parse("שבת")
        clamped = search(corpus, [query], limit=5, offset=-50)["groups"][0]["results"]
        zero = search(corpus, [query], limit=5, offset=0)["groups"][0]["results"]
        assert [r["citation"] for r in clamped] == [r["citation"] for r in zero]


class TestMultiQuery:
    def test_comma_separates_independent_or_queries(self, corpus):
        queries = [Query.parse("שבת"), Query.parse("ברכה")]
        result = search(corpus, queries)
        assert len(result["groups"]) == 2
        assert result["groups"][0]["query"] == "שבת"
        assert result["groups"][1]["query"] == "ברכה"

    def test_unit_filter_restricts_results(self, corpus):
        query = Query.parse("שבת")
        unfiltered = search(corpus, [query])["groups"][0]["total"]
        filtered = search(corpus, [query], unit_filter="קיצור שלחן ערוך")["groups"][0]["total"]
        assert 0 < filtered == unfiltered


class TestApi:
    def test_health(self, client):
        body = client.get("/api/health").json()
        assert body["status"] == "ok"
        assert body["units"] == 1
        assert body["license"] == "Public Domain"

    def test_health_reports_the_processes_memory_where_the_system_can_tell(
        self, client, monkeypatch
    ):
        import app.main as main

        monkeypatch.setattr(main, "operator_token", "t" * 32)
        operator = {"Authorization": f"Bearer {'t' * 32}"}
        memory = client.get("/api/health", headers=operator).json()["memory"]
        assert memory is None or memory["peakMb"] >= memory["residentMb"] > 0

    def test_health_reports_enabled_and_loaded_books(self, client):
        body = client.get("/api/health").json()
        assert body["books"] == [
            "kitzur-shulchan-arukh",
            "shulchan-arukh",
            "mishneh-torah",
            "tur",
            "mesillat-yesharim",
            "kuzari",
            "mishnah-berurah",
            "duties-of-the-heart",
            "nefesh-hachayim",
            "orot",
            "shemirat-halashon",
            "orchot-tzadikim",
            "sefer-hachinukh",
            "netivot-olam",
            "horeb",
            "gevurot-hashem",
            "sefer-haikkarim",
            "guide-for-the-perplexed",
            "olat-reiyah",
            "shemonah-kevatzim",
            "midbar-shur",
            "lenevukhei-hador",
            "tanya",
            "sefat-emet",
            "orot-hakodesh",
            "orot-hateshuvah",
            "orot-hatorah",
            "musar-avikha",
            "middot-haraayah",
            "maamar-hador",
            "peninei-halakhah",
        ]
        assert "kitzur-shulchan-arukh" in body["loadedBooks"]

    def test_books_endpoint_describes_enabled_books_without_loading_them(self, client):
        body = client.get("/api/books").json()
        assert body["default"] == "kitzur-shulchan-arukh"
        assert [book["id"] for book in body["books"]] == [
            "kitzur-shulchan-arukh",
            "shulchan-arukh",
            "mishneh-torah",
            "tur",
            "mesillat-yesharim",
            "kuzari",
            "mishnah-berurah",
            "duties-of-the-heart",
            "nefesh-hachayim",
            "orot",
            "shemirat-halashon",
            "orchot-tzadikim",
            "sefer-hachinukh",
            "netivot-olam",
            "horeb",
            "gevurot-hashem",
            "sefer-haikkarim",
            "guide-for-the-perplexed",
            "olat-reiyah",
            "shemonah-kevatzim",
            "midbar-shur",
            "lenevukhei-hador",
            "tanya",
            "sefat-emet",
            "orot-hakodesh",
            "orot-hateshuvah",
            "orot-hatorah",
            "musar-avikha",
            "middot-haraayah",
            "maamar-hador",
            "peninei-halakhah",
        ]
        kitzur = body["books"][0]
        assert kitzur["en"] == "Kitzur Shulchan Arukh"
        assert kitzur["citationScheme"] == "chapter"
        assert kitzur["units"] == 1
        assert kitzur["license"] == "Public Domain"
        assert kitzur["loaded"] is True
        assert kitzur["group"] == {"id": "halakha", "he": "הלכה", "en": "Halakhah"}
        assert [book["group"]["id"] for book in body["books"]] == [
            "halakha",
            "halakha",
            "halakha",
            "halakha",
            "mussar",
            "machshava",
            "halakha",
            "machshava",
            "machshava",
            "machshava",
            "mussar",
            "mussar",
            "halakha",
            "machshava",
            "machshava",
            "machshava",
            "machshava",
            "machshava",
            "machshava",
            "machshava",
            "machshava",
            "machshava",
            "chasidut",
            "chasidut",
            "machshava",
            "machshava",
            "machshava",
            "machshava",
            "machshava",
            "machshava",
            "halakha",
        ]

    @pytest.mark.parametrize(
        "path",
        [
            "/api/search?q=שבת&book=nope",
            "/api/units?book=nope",
            "/api/proximity?a=שבת&b=מלאכה&book=nope",
        ],
    )
    def test_unknown_book_is_a_400_with_a_stable_code(self, client, path):
        response = client.get(path)
        assert response.status_code == 400
        assert response.json()["code"] == "unknown_book"

    def test_book_parameter_defaults_to_the_default_book(self, client):
        explicit = client.get("/api/search?q=שבת&book=kitzur-shulchan-arukh&limit=3").json()
        implicit = client.get("/api/search?q=שבת&limit=3").json()
        assert explicit == implicit

    def test_search_results_carry_their_book_and_ref(self, client):
        first = client.get("/api/search?q=שבת&limit=1").json()["groups"][0]["results"][0]
        assert first["book"] == "kitzur-shulchan-arukh"
        assert first["ref"] == [first["chapter"], first["section"]]

    def test_units_endpoint(self, client):
        body = client.get("/api/units").json()
        assert [t["en"] for t in body["units"]] == ["Kitzur Shulchan Arukh"]

    def test_search_single_word(self, client):
        body = client.get("/api/search", params={"q": "שבת"}).json()
        assert len(body["groups"]) == 1
        assert body["groups"][0]["total"] > 300

    def test_search_multi_term(self, client):
        body = client.get("/api/search", params={"q": "שבת, ברכה"}).json()
        assert len(body["groups"]) == 2

    def test_search_phrase(self, client):
        body = client.get("/api/search", params={"q": "בית הכנסת"}).json()
        assert body["groups"][0]["isPhrase"] is True

    def test_search_phrase_includes_prefixed_first_word_matches(self, client):
        """A phrase group carries both tiers, exact matches first."""
        body = client.get("/api/search", params={"q": "בית הכנסת", "limit": 200}).json()
        group = body["groups"][0]
        assert group["exactTotal"] > 0
        assert group["prefixTotal"] > 0
        assert group["total"] == group["exactTotal"] + group["prefixTotal"]
        assert all(r["kind"] == "exact" for r in group["results"][: group["exactTotal"]])

        tail = client.get(
            "/api/search", params={"q": "בית הכנסת", "limit": 5, "offset": group["exactTotal"]}
        ).json()["groups"][0]
        assert all(r["kind"] == "withPrefix" for r in tail["results"])

    def test_before_after_are_clamped(self, client):
        body = client.get("/api/search", params={"q": "שבת", "before": 999, "after": 0}).json()
        assert body["before"] == 50  # MAX_CONTEXT
        assert body["after"] == 1  # MIN_CONTEXT

    def test_offset_pages_through_a_groups_own_results(self, client):
        first = client.get("/api/search", params={"q": "שבת", "limit": 20}).json()
        second = client.get("/api/search", params={"q": "שבת", "limit": 20, "offset": 20}).json()
        assert first["groups"][0]["results"] != second["groups"][0]["results"]
        assert first["groups"][0]["total"] == second["groups"][0]["total"]

    def test_empty_query_is_rejected(self, client):
        response = client.get("/api/search", params={"q": "  ,  "})
        assert response.status_code == 400
        assert response.json()["code"] == "empty"

    def test_non_hebrew_is_rejected(self, client):
        response = client.get("/api/search", params={"q": "abc"})
        assert response.status_code == 400
        assert response.json()["code"] == "invalid_query"

    def test_too_many_terms_are_rejected(self, client):
        response = client.get("/api/search", params={"q": "א, ב, ג, ד, ה, ו"})
        assert response.status_code == 400
        assert response.json()["code"] == "too_many"

    def test_proximity_endpoint(self, client):
        body = client.get("/api/proximity", params={"a": "שבת", "b": "מלאכה", "within": 6}).json()
        assert body["total"] > 0

    def test_static_assets_force_revalidation(self, client):
        response = client.get("/")
        assert response.headers["cache-control"] == "no-cache"

    @pytest.mark.parametrize("path", ["/", "/app.js", "/api/books"])
    def test_every_response_carries_the_security_headers(self, client, path):
        response = client.get(path)
        assert {name: response.headers.get(name) for name in SECURITY_HEADERS} == SECURITY_HEADERS

    def test_a_caller_forging_new_visitors_is_held_back_by_its_proxy_address(
        self, client, monkeypatch
    ):
        monkeypatch.setattr(
            main, "hop_limiter", RateLimiter(RateLimitConfig(per_minute=60, burst=2), lambda: 0.0)
        )
        statuses = [
            client.get(
                "/api/health", headers={"X-Forwarded-For": f"198.51.100.{n}, 203.0.113.9"}
            ).status_code
            for n in range(3)
        ]

        assert statuses == [200, 200, 429]

    def test_a_client_over_its_limit_gets_429_and_others_do_not(self, client, monkeypatch):
        monkeypatch.setattr(
            main, "rate_limiter", RateLimiter(RateLimitConfig(per_minute=60, burst=1), lambda: 0.0)
        )
        visitor = {"X-Forwarded-For": "203.0.113.7, 76.76.21.9"}

        first = client.get("/api/health", headers=visitor)
        refused = client.get("/api/health", headers=visitor)
        other = client.get("/api/health", headers={"X-Forwarded-For": "198.51.100.2"})
        page = client.get("/", headers=visitor)

        assert first.status_code == 200
        assert refused.status_code == 429
        assert refused.json()["code"] == "rate_limited"
        assert refused.headers["Retry-After"] == "1"
        assert (
            refused.headers["Content-Security-Policy"]
            == SECURITY_HEADERS["Content-Security-Policy"]
        )
        assert other.status_code == 200
        assert page.status_code == 200

    def test_page_opens_with_a_link_that_skips_to_the_main_content(self, client):
        """The first Tab stop jumps past the header to <main>, named in every language."""
        page = client.get("/").text
        body = page[page.index("<body>") + len("<body>") :].lstrip()
        i18n = (Path(__file__).resolve().parent.parent / "static" / "i18n.js").read_text()

        assert body.startswith('<a class="skip-link" href="#main" data-i18n="a11y.skipToMain">')
        assert 'id="main" tabindex="-1"' in page
        assert i18n.count('"a11y.skipToMain":') == 3

    def test_daily_reminder_is_offered_in_every_language(self, client):
        """The daily view carries the reminder controls, and each language has their words."""
        page = client.get("/").text
        i18n = (Path(__file__).resolve().parent.parent / "static" / "i18n.js").read_text()

        for element_id in (
            "daily-reminder-card",
            "reminder-items",
            "reminder-add-time",
            "reminder-alarm",
            "daily-reminder-app",
            "daily-reminder-save",
        ):
            assert f'id="{element_id}"' in page
        for key in (
            "reminderHeading",
            "reminderTime",
            "reminderSave",
            "reminderTitle",
            "reminderToast",
            "reminderApp",
            "reminderAppOff",
            "reminderAppOn",
            "reminderAppTitle",
            "reminderNote",
            "reminderAddTime",
            "reminderDays",
            "reminderMore",
            "reminderAlarm",
            "reminderGoogle",
            "reminderAllDays",
            "reminderClock",
        ):
            assert i18n.count(f'"daily.{key}":') == 3

    def test_reader_offers_the_day_before_in_every_language(self, client):
        """A day opened from the calendar can switch to the day before in the reader."""
        page = client.get("/").text
        i18n = (Path(__file__).resolve().parent.parent / "static" / "i18n.js").read_text()

        assert 'id="reader-day-switch"' in page
        for key in ("dayPrev", "dayPrevOther", "dayBack", "dayBackOther"):
            assert i18n.count(f'"reader.{key}":') == 3

    def test_reader_can_count_how_many_times_a_page_was_learned(self, client):
        """The reader has a plus and a minus beside the learned mark, in every language."""
        page = client.get("/").text
        i18n = (Path(__file__).resolve().parent.parent / "static" / "i18n.js").read_text()

        for element_id in ("reader-done-times", "reader-times-minus", "reader-times-plus"):
            assert f'id="{element_id}"' in page
        for key in ("doneOnce", "doneTimes", "timesMore", "timesLess"):
            assert i18n.count(f'"reader.{key}":') == 3

    def test_footer_has_the_healing_names_before_the_memorial_ones(self, client):
        """The healing list comes first in the footer row, so it sits right of the memorial one."""
        page = client.get("/").text
        i18n = (Path(__file__).resolve().parent.parent / "static" / "i18n.js").read_text()

        assert page.index("footer-healing") < page.index('data-i18n="footer.memorialTitle"')
        assert "לרפואת" in page
        assert i18n.count('"footer.healingTitle":') == 3

    def test_learned_mark_is_repeated_below_the_text_and_logged_in_the_calendar(self, client):
        """The learned mark repeats below the text; the calendar lists a day's learned pages."""
        page = client.get("/").text
        i18n = (Path(__file__).resolve().parent.parent / "static" / "i18n.js").read_text()

        for element_id in (
            "reader-done-bottom",
            "reader-done-times-bottom",
            "reader-times-minus-bottom",
            "reader-times-plus-bottom",
            "daily-learned-log",
        ):
            assert f'id="{element_id}"' in page
        assert i18n.count('"daily.learnedOnDay":') == 3
        assert i18n.count('"chat.externalEmpty":') == 3
        assert i18n.count('"daily.kavanuDone":') == 3
        assert i18n.count('"aiSettings.localModels":') == 3

    def test_reader_has_the_ai_button_and_the_info_line(self, client):
        """The AI button sits by the note button and the page information has its own line."""
        page = client.get("/").text
        i18n = (Path(__file__).resolve().parent.parent / "static" / "i18n.js").read_text()

        for element_id in ("reader-ai-toggle", "reader-info"):
            assert f'id="{element_id}"' in page
        for key in (
            "reader.aiToggle",
            "reader.aiOnPart",
            "reader.infoLink",
            "chat.quoteHeading",
            "chat.quoteMore",
            "chat.quoteLess",
            "chat.quoteRemove",
        ):
            assert i18n.count(f'"{key}":') == 3

    def test_vercel_sends_the_same_security_headers_as_the_server(self):
        config = json.loads((Path(__file__).parent.parent / "vercel.json").read_text())
        rules = [rule for rule in config["headers"] if rule["source"] == "/(.*)"]
        assert [{h["key"]: h["value"] for h in rule["headers"]} for rule in rules] == [
            SECURITY_HEADERS
        ]

    def test_spa_is_served_at_the_root(self, client):
        response = client.get("/")
        assert response.status_code == 200
        assert 'dir="rtl"' in response.text


class TestOtherBooks:
    """Each book is cited in its own numbering, split into units where it has parts."""

    @pytest.mark.parametrize(
        ("book", "units", "license", "scheme"),
        [
            ("mesillat-yesharim", 2, "Public Domain", "chapter"),
            ("kuzari", 1, "CC-BY-SA", "chapter"),
        ],
    )
    def test_listed_with_its_scheme_and_license(self, client, book, units, license, scheme):
        listed = {b["id"]: b for b in client.get("/api/books").json()["books"]}[book]
        assert (listed["units"], listed["license"], listed["citationScheme"]) == (
            units,
            license,
            scheme,
        )

    @pytest.mark.parametrize(
        ("book", "other_licenses"),
        [
            ("kitzur-shulchan-arukh", []),
            ("tur", []),
            ("shulchan-arukh", ["unknown"]),
            ("mishneh-torah", ["CC-BY-SA", "unknown"]),
            ("mishnah-berurah", ["unknown"]),
        ],
    )
    def test_a_book_lists_the_licenses_some_of_its_parts_carry_instead(
        self, client, book, other_licenses
    ):
        listed = {b["id"]: b for b in client.get("/api/books").json()["books"]}[book]
        assert listed["otherLicenses"] == other_licenses

    def test_mishneh_torah_units_are_grouped_by_sefer(self, client):
        units = client.get("/api/units", params={"book": "mishneh-torah"}).json()["units"]
        assert {u["workEn"] for u in units} >= {"Introduction", "Sefer Madda", "Sefer Shoftim"}
        assert len({u["en"] for u in units}) == 88

    def test_the_tur_has_every_siman_of_orach_chayim(self, client):
        body = client.get(
            "/api/search",
            params={"q": "נטילת ידים", "book": "tur", "unit": "טור, אורח חיים", "limit": 200},
        ).json()
        assert body["groups"][0]["total"] > 0
        corpus = library.corpus("tur")
        oc = corpus.unit_by_en("Tur, Orach Chayim")
        assert oc.ref_at(len(oc) - 1)[0] == 697

    @pytest.mark.parametrize(
        ("book", "word", "citation_en", "url"),
        [
            ("kuzari", "הכוזרי", "Kuzari 1:3", "https://www.sefaria.org/Kuzari.1.3"),
            (
                "shulchan-arukh",
                "נטילת ידים",
                "Shulchan Arukh, Orach Chayim 4:1",
                "https://www.sefaria.org/Shulchan_Arukh,_Orach_Chayim.4.1",
            ),
            (
                "mesillat-yesharim",
                "זריזות",
                "Mesillat Yesharim, Introduction 43",
                "https://www.sefaria.org/Mesillat_Yesharim,_Introduction.43",
            ),
        ],
    )
    def test_the_first_hit_is_cited_in_the_books_own_numbering(
        self, client, book, word, citation_en, url
    ):
        first = client.get("/api/search", params={"q": word, "book": book, "limit": 1}).json()[
            "groups"
        ][0]["results"][0]
        assert (first["citationEn"], first["sefariaUrl"]) == (citation_en, url)

    def test_a_term_of_one_book_is_not_in_another(self, client):
        def total(book):
            body = client.get("/api/search", params={"q": "הכוזרי", "book": book}).json()
            return body["groups"][0]["total"]

        assert total("kuzari") > 0
        assert total("kitzur-shulchan-arukh") == 0

    def test_a_works_parts_can_be_filtered_by_name(self, client):
        body = client.get(
            "/api/search",
            params={"q": "זריזות", "book": "mesillat-yesharim", "unit": "מסילת ישרים, הקדמה"},
        ).json()
        assert {r["citationEn"].split(" ")[2] for r in body["groups"][0]["results"]} == {
            "Introduction"
        }


class TestValidationExceptionHandler:
    def test_a_missing_field_gets_the_error_envelope_naming_it(self, client):
        response = client.get("/api/search")

        assert response.status_code == 422
        assert response.json() == {
            "error": "Invalid request: query.q: Field required",
            "code": None,
        }

    @pytest.mark.parametrize(
        "body", [{"groups": "do-not-echo-me"}, {"groups": [], "do-not-echo-me": 1}]
    )
    def test_a_submitted_value_or_key_is_not_echoed_back(self, client, body):
        response = client.post("/api/analyze/prompt", json=body)

        assert response.status_code == 422
        assert "do-not-echo-me" not in response.json()["error"]
