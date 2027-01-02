"""Hebrew/Aramaic text normalization primitives.

The Sefaria "merged" version used here turned out to be niqqud-vocalized (no
cantillation trope, since the Talmud isn't chanted with Torah trope, but full
vowel points) rather than the plain unpointed print originally assumed --
confirmed against the real corpus, not assumed. So there is real Masoretic-
style apparatus to handle after all: niqqud is kept in the raw/display form
of a word (the text should read exactly as printed) and stripped only from
the normalized form used for matching -- the same raw/normalized split the
Tanakh app uses, for the same reason.
"""

from __future__ import annotations

import re
import unicodedata

# The 22 Hebrew consonants, including the five final forms.
HEBREW_LETTERS = r"א-ת"
NON_LETTERS = re.compile(f"[^{HEBREW_LETTERS}]+")

# Niqqud (vowel points). No cantillation range (U+0591-U+05AF) has actually
# been seen in this corpus -- the Talmud isn't chanted with Torah trope -- but
# stripping it too costs nothing and guards against a future source that has it.
_MARK_CHARS = r"֑-ֽֿ-ׇׅ"
MARKS = re.compile(f"[{_MARK_CHARS}]")

# Geresh and gershayim (Hebrew or ASCII), which mark an abbreviation such as הרמב״ם
# or ה׳. Inside a word they are part of it; a geresh after a word's last letter
# belongs to it too. A closing double quote does not: it is far more often the end
# of a quotation than part of a word, so it is left out.
_ABBREVIATION_MARKS = "\u05f3\u05f4'\"\u2019"
ABBREVIATION_MARKS = re.compile(f"[{_ABBREVIATION_MARKS}]")

# A word "as printed": a run of Hebrew letters and the niqqud marks attached
# to them. Matching letters alone would fragment a vocalized word into one
# piece per letter, splitting at every vowel point in between.
_RUN = f"[{HEBREW_LETTERS}{_MARK_CHARS}]+"
WORD_RUN = re.compile(f"{_RUN}(?:[{_ABBREVIATION_MARKS}]{_RUN})*[\u05f3'\u2019]?")

# אותיות מנצפ"ך סופיות — final forms mapped onto their regular counterparts,
# so a query for "אביי" matches text however its neighbours' finals fall.
FINALS = {
    "ך": "כ",
    "ם": "מ",
    "ן": "נ",
    "ף": "פ",
    "ץ": "צ",
}
_FINALS_TABLE = str.maketrans(FINALS)


def normalize_finals(text: str) -> str:
    """Rewrite final letter forms as their regular forms (ם -> מ, ן -> נ, …)."""
    return text.translate(_FINALS_TABLE)


def strip_marks(text: str) -> str:
    """Remove niqqud and cantillation marks, leaving everything else as written.

    That is the ``MARKS`` set (U+0591-U+05BD and U+05BF-U+05C7); letters, spacing,
    maqaf (־, which joins words) and ordinary punctuation stay. This is for
    showing the text as the unpointed print has it; matching uses
    :func:`tokenize`, which also folds final letters.

    Args:
        text: Hebrew or Aramaic text, vocalized or not.

    Returns:
        ``text`` without those marks.
    """
    return MARKS.sub("", text)


# Modern punctuation the printed page does not have. The colon, geresh and gershayim
# stay: the print uses them (the end of a statement, abbreviations). A hyphen that
# sits directly between two letters stays too: it marks a range such as ו-ט, and
# removing it would split the range into two unrelated letters.


# The letters that attach to the front of a word, alone or together: ו ה ב כ ל מ ש, and Aramaic ד.
_PREFIX = re.compile("[והבכלמשד]{1,4}")


def is_prefix(letters: str) -> bool:
    """True if ``letters`` can stand attached before a word, as in ו, וכש or דמ."""
    return _PREFIX.fullmatch(letters) is not None


def pointed_form(raw: str) -> str:
    """A word with its niqqud in one canonical form, for comparing pointed words.

    Unicode normalization puts the marks on a letter in a fixed order, so a dagesh
    typed before or after a vowel is the same word, and final letters are folded.

    Args:
        raw: A word as printed or as typed, with its niqqud.

    Returns:
        The word with its marks in canonical order and its final letters folded.
    """
    return normalize_finals(unicodedata.normalize("NFC", raw))


def has_marks(text: str) -> bool:
    """True if the text carries at least one niqqud or cantillation mark."""
    return MARKS.search(text) is not None


def has_hebrew(text: str) -> bool:
    """True if the text contains at least one Hebrew consonant."""
    return bool(NON_LETTERS.sub("", text))


def words(text: str) -> list[str]:
    """Split text into normalized words, the way :func:`tokenize` splits the corpus.

    Maqaf (־) and all other non-letter characters split the words around
    them, matching how the text is actually read: אשר־אמר is two words.
    An abbreviation's geresh or gershayim stays inside the word and is dropped
    from its normalized form, so רמב״ם, רמב"ם and רמבם are the same query.
    """
    return [normalized for _, normalized in tokenize(text)]


def tokenize(text: str) -> list[tuple[str, str]]:
    """Split text into (raw, normalized) word pairs, in reading order.

    ``raw`` keeps niqqud, exactly as printed -- for display.
    ``normalized`` has niqqud stripped and finals folded -- for matching.

    Works directly off runs of Hebrew letters (with their attached niqqud)
    rather than off whitespace, for two reasons: a maqaf joining two words
    within what looks like a single whitespace-delimited chunk (אשר־אמר)
    still yields two separate tokens instead of one fused word; and a
    vocalized word's vowel points sit *between* its letters, so a run of
    letters alone would fragment the word at every niqqud mark rather than
    treating the whole thing as one token.
    """
    tokens = []
    for match in WORD_RUN.finditer(text):
        raw = match.group()
        normalized = normalize_finals(ABBREVIATION_MARKS.sub("", MARKS.sub("", raw)))
        if normalized:
            tokens.append((raw, normalized))
    return tokens


# --- Hebrew numerals (gematria), for daf citations ---------------------------

_GEMATRIA = [
    (400, "ת"),
    (300, "ש"),
    (200, "ר"),
    (100, "ק"),
    (90, "צ"),
    (80, "פ"),
    (70, "ע"),
    (60, "ס"),
    (50, "נ"),
    (40, "מ"),
    (30, "ל"),
    (20, "כ"),
    (10, "י"),
    (9, "ט"),
    (8, "ח"),
    (7, "ז"),
    (6, "ו"),
    (5, "ה"),
    (4, "ד"),
    (3, "ג"),
    (2, "ב"),
    (1, "א"),
]


def he_number(value: int) -> str:
    """Format an integer as a Hebrew numeral: 2 -> ב, 15 -> ט״ו, 96 -> צ״ו.

    15 and 16 are traditionally written ט״ו / ט״ז rather than spelling out
    the divine name. A single letter takes no gershayim; two or more take one
    before the last letter (קס״ג, not קסג).
    """
    if value <= 0:
        return str(value)

    letters: list[str] = []
    remainder = value
    while remainder > 0:
        if remainder == 15:
            letters.append("טו")
            break
        if remainder == 16:
            letters.append("טז")
            break
        for number, letter in _GEMATRIA:
            if remainder >= number:
                letters.append(letter)
                remainder -= number
                break

    text = "".join(letters)
    if len(text) == 1:
        return text
    return f"{text[:-1]}״{text[-1]}"
