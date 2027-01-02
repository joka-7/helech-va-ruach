"""Tests for static/privacy.html: it names every kind of data the app keeps in the browser."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PRIVACY_PAGE = ROOT / "static" / "privacy.html"

# The phrase on the privacy page that covers each kind of data.
SETTINGS = "הגדרות התצוגה"
STUDY = "הלימוד שלכם"
SAVED = "דפים וחיפושים ששמרתם"
AI = "מפתחות API"
DRIVE = "אישור הגישה של Google"
ACCOUNT = "כתובת הדוא״ל של החשבון"
DEVICE = "מזהה אקראי של המכשיר"
OTHER_DEVICES = "האחרונים שהגיעו ממכשירים אחרים"
MARKS = "סימונים טכניים"
OFFLINE = "עותק של קבצי האפליקציה"
RETURN = "אז קבענו"
SEARCH_BOOKS = "ספרים ששמרתם לחיפוש בלי אינטרנט"

# Every name the code stores data under in this browser (localStorage, sessionStorage, IndexedDB
# and the service worker's cache), with the phrase that covers it. A new name fails
# test_every_stored_name_is_covered until it is added here: the moment to check that the privacy
# page still says what stays on the device.
COVERED_BY = {
    "helech-va-ruach:keep-ahead": SETTINGS,
    "helech-va-ruach:keep-ahead-wifi": SETTINGS,
    "helech-va-ruach:locale": SETTINGS,
    "helech-va-ruach:book": SETTINGS,
    "helech-va-ruach:search-lang": SETTINGS,
    "helech-va-ruach:text-lang": SETTINGS,
    "helech-va-ruach:show-numbers": SETTINGS,
    "helech-va-ruach:reader-buttons": SETTINGS,
    "helech-va-ruach:theme": SETTINGS,
    "helech-va-ruach:text-size": SETTINGS,
    "helech-va-ruach:read-commentaries": SETTINGS,
    "helech-va-ruach:paras-open": SETTINGS,
    "helech-va-ruach:calendar": SETTINGS,
    "helech-va-ruach:daily": SETTINGS,
    "helech-va-ruach:bookmarks": STUDY,
    "helech-va-ruach:places": STUDY,
    "helech-va-ruach:notes": STUDY,
    "helech-va-ruach:learned": STUDY,
    "helech-va-ruach:learned-pages": STUDY,
    "helech-va-ruach:done-times": STUDY,
    "helech-va-ruach:read": STUDY,
    "helech-va-ruach:saved": SAVED,
    "helech-va-ruach:ai-config": AI,
    "helech-va-ruach:ai-external-chat-favorite": AI,
    "helech-va-ruach:drive-on": DRIVE,
    "helech-va-ruach:drive-token": DRIVE,
    "helech-va-ruach:resume": STUDY,
    "helech-va-ruach:drive-ledger": DRIVE,
    "helech-va-ruach:drive-marks": DRIVE,
    "helech-va-ruach:drive-deleted": DRIVE,
    "helech-va-ruach:drive-account": ACCOUNT,
    "helech-va-ruach:drive-device": DEVICE,
    "helech-va-ruach:drive-recent-sig": DEVICE,
    "helech-va-ruach:recent-remote": OTHER_DEVICES,
    "helech-va-ruach:recent-hidden": OTHER_DEVICES,
    "helech-va-ruach:tour-seen": MARKS,
    "helech-va-ruach:guide-tried": MARKS,
    "helech-va-ruach:guide-stopped": MARKS,
    "helech-va-ruach:reminder-time": MARKS,
    "helech-va-ruach:installed": MARKS,
    "helech-va-ruach:install-offer": MARKS,
    "helech-va-ruach:offline-offer": MARKS,
    "helech-va-ruach:persist-asked": MARKS,
    "helech-va-ruach:locale-changed": MARKS,
    "helech-va-ruach:recent-limit": MARKS,
    "helech-va-ruach": SAVED,
    "helech-va-ruach-saved": SAVED,
    "helech-va-ruach-shell-v3": OFFLINE,
    "helech-va-ruach-search-v1": SEARCH_BOOKS,
    "helech-va-ruach-offline-v1": OFFLINE,
    "kavanu-return": RETURN,
}

# A storage name written out as a string, and the keys drive-sync.js builds from its prefix. A name
# assembled any other way (`KEY.replace(...)`) is not seen; give such names their own literal.
STORED_NAME = re.compile(r"[\"'`]((?:helech-va-ruach)(?:[:-][\w.-]+)?|kavanu-return)[\"'`]")
DRIVE_KEY = re.compile(r'prefix \+ ":([\w-]+)"')


def stored_names() -> set[str]:
    """Every storage name in the page's code (static/*.js and the React sources)."""
    sources = [*(ROOT / "static").glob("*.js"), *(ROOT / "frontend" / "src").rglob("*.ts*")]
    names: set[str] = set()
    for path in sources:
        code = path.read_text(encoding="utf-8")
        names |= set(STORED_NAME.findall(code))
        names |= {f"helech-va-ruach:{suffix}" for suffix in DRIVE_KEY.findall(code)}
    return names


class TestPrivacyPage:
    def test_every_stored_name_is_covered(self):
        assert stored_names() - COVERED_BY.keys() == set()

    def test_lists_no_name_the_code_no_longer_uses(self):
        assert COVERED_BY.keys() - stored_names() == set()

    @pytest.mark.parametrize("phrase", sorted(set(COVERED_BY.values())))
    def test_names_each_kind_of_stored_data(self, phrase):
        assert phrase in PRIVACY_PAGE.read_text(encoding="utf-8")
