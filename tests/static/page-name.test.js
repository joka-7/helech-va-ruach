"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const { split } = require("../../static/page-name.js");

test("split puts the book's name apart from the rest", () => {
  const cases = [
    ["a part of a book", "משנה תורה, הלכות יסודי התורה", "משנה תורה", "משנה תורה", "הלכות יסודי התורה א"],
    ["a commentary", "קצות החושן על שולחן ערוך חושן משפט", "קצות החושן", "קצות החושן", "על שולחן ערוך חושן משפט א"],
    ["a commentary in English", "Turei Zahav on Shulchan Arukh, Orach Chayim", "Turei Zahav", "Turei Zahav", "on Shulchan Arukh, Orach Chayim א"],
    ["a title with a comma of its own", "Netivot HaMishpat, Beurim on Shulchan Arukh", "Netivot HaMishpat, Beurim", "Netivot HaMishpat, Beurim", "on Shulchan Arukh א"],
    ["a title written another way", "שפתי כהן על שולחן ערוך יורה דעה", "שפתי כהן (הש״ך)", "שפתי כהן", "על שולחן ערוך יורה דעה א"],
    ["a title inside a longer word", "אורים ותומים, אורים", "אורים", "אורים ותומים", "אורים א"],
    ["a title that says what it is on", "הגהות רבנו פרץ על ספר מצוות קטן", "הגהות רבנו פרץ על ספר מצוות קטן", "הגהות רבנו פרץ", "על ספר מצוות קטן א"],
    ["one word that is no name", "ביאור על ספר המצוות לרס״ג, הקדמה", "ביאור על ספר המצוות לרס״ג", "ביאור על ספר המצוות לרס״ג", "הקדמה א"],
    ["one word that is the title", "כרתי על שולחן ערוך יורה דעה", "כרתי", "כרתי", "על שולחן ערוך יורה דעה א"],
    ["a part with no separator", "באר היטב אורח חיים", "באר היטב", "באר היטב", "אורח חיים א"],
  ];
  for (const [what, part, title, book, rest] of cases) {
    assert.deepEqual(split(part + " א", part, title), { book, rest }, what);
  }
});

test("split leaves a name that is only the book's", () => {
  assert.deepEqual(split("מסילת ישרים א", "מסילת ישרים", "מסילת ישרים"), { book: "מסילת ישרים א", rest: "" });
  assert.deepEqual(split("קיצור שלחן ערוך א", "קיצור שלחן ערוך", "קיצור שולחן ערוך"), { book: "קיצור שלחן ערוך א", rest: "" });
});
