/*
 * The page's name in the reader, in two parts: the book's name stands beside the buttons, and the rest,
 * with the chapter, on a line of its own under them. Names here are too long to stand whole beside them.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.PageName = factory();
})(typeof self === "undefined" ? this : self, function () {
  "use strict";

  var COMMA = ", ";
  var ON = / (?:על|on) /; // a commentary, on another book

  // name: "משנה תורה, הלכות יסודי התורה א"; part: the same without its chapter; book: the book's title.
  // -> {book, rest}, with an empty rest for a name that is only the book's.
  function split(name, part, book) {
    var titled = part.indexOf(book) === 0;
    var end = titled ? book.length : 0; // a comma inside the title is not the end of it
    var comma = part.indexOf(COMMA, end);
    var on = part.search(ON);
    // One word alone, as in "ביאור על ספר המצוות", names no book, unless it is the whole title.
    var commentary = on > 0 && (on === end || part.slice(0, on).indexOf(" ") > 0);
    if (commentary && (comma < 0 || on < comma)) return { book: name.slice(0, on), rest: name.slice(on + 1) };
    // The comma is not shown: the line break stands for it.
    if (comma > 0) return { book: name.slice(0, comma), rest: name.slice(comma + COMMA.length) };
    if (titled && part.charAt(end) === " ") return { book: book, rest: name.slice(end + 1) };
    return { book: name, rest: "" };
  }

  return { split: split };
});
