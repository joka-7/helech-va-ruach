"""Tests for the reading routes in app/main.py, against the committed archives."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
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
