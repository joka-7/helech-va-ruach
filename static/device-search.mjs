// The Hebrew text search of app/search.py, run on the phone over the same datasets, so the app
// searches with no network. tests/test_device_search.py runs both on the same queries and fails
// when they part. Each function follows its Python namesake.
//
// A unit is kept as its paragraphs plus one string of its normalized words, " w w w ": finding a
// word, a word's ending or a phrase is then a substring search, with no index to build or hold.

// Letters and their marks; a geresh or gershayim inside an abbreviation stays part of the word.
const WORD_RUN = /[א-ת\u0591-\u05BD\u05BF-\u05C7]+(?:[\u05f3\u05f4'"\u2019][א-ת\u0591-\u05BD\u05BF-\u05C7]+)*[\u05f3'\u2019]?/g;
const ABBREVIATION_MARKS = /[\u05f3\u05f4'"\u2019]/g;
const MARKS = /[\u0591-\u05BD\u05BF-\u05C7]/g;
const HEBREW_LETTER = /[א-ת]/;
const FINALS = { ך: "כ", ם: "מ", ן: "נ", ף: "פ", ץ: "צ" };
const PREFIX = /^[והבכלמשד]{1,4}$/; // is_prefix in app/hebrew.py
const SEPARATORS = /[,،;]/;
const MAX_QUERIES = 5;
const DEFAULT_LIMIT = 50;
const MAX_LIMIT = 200;
const DEFAULT_CONTEXT = 5;
const MAX_CONTEXT = 50;

const normalizeFinals = (text) => text.replace(/[ךםןףץ]/g, (letter) => FINALS[letter]);
const pointedForm = (word) => normalizeFinals(word.normalize("NFC"));
const hasMarks = (word) => word.search(MARKS) !== -1;

/** (raw, normalized) words in reading order: app/hebrew.py's tokenize. */
function tokenize(text) {
  const tokens = [];
  for (const [raw] of text.matchAll(WORD_RUN)) {
    const word = normalizeFinals(raw.replace(MARKS, "").replace(ABBREVIATION_MARKS, ""));
    if (word) tokens.push({ raw, word });
  }
  return tokens;
}

const GEMATRIA = [[400, "ת"], [300, "ש"], [200, "ר"], [100, "ק"], [90, "צ"], [80, "פ"], [70, "ע"],
  [60, "ס"], [50, "נ"], [40, "מ"], [30, "ל"], [20, "כ"], [10, "י"], [9, "ט"], [8, "ח"], [7, "ז"],
  [6, "ו"], [5, "ה"], [4, "ד"], [3, "ג"], [2, "ב"], [1, "א"]];

function heNumber(value) {
  if (value <= 0) return String(value);
  let text = "";
  let rest = value;
  while (rest > 0) {
    if (rest === 15 || rest === 16) {
      text += rest === 15 ? "טו" : "טז";
      break;
    }
    const [number, letter] = GEMATRIA.find(([n]) => rest >= n);
    text += letter;
    rest -= number;
  }
  return text.length === 1 ? text : `${text.slice(0, -1)}״${text.slice(-1)}`;
}

/** app/citation.py: how a location is cited and linked, by the unit's scheme. */
function cite(unit, ref) {
  const slug = unit.sefariaTitle.replaceAll(" ", "_");
  const names = unit.scheme === "section" ? ["section"] : ["chapter", "section", "segment"];
  const printed = ref.slice(0, 2);
  return {
    fields: Object.fromEntries(ref.map((part, i) => [names[i], part])),
    citation: `${unit.he} ${printed.map(heNumber).join(":")}`,
    citationEn: `${unit.en} ${printed.join(":")}`,
    sefariaUrl: `https://www.sefaria.org/${slug}.${ref.join(".")}`,
  };
}

function indexUnit(entry, bookScheme) {
  const texts = [];
  const refs = [];
  const starts = [];
  const offsets = []; // where each word starts in `words`
  const parts = [" "];
  let length = 1;
  for (const section of entry.sections) {
    for (const text of section.segments) {
      const tokens = tokenize(text);
      if (!tokens.length) continue;
      texts.push(text);
      refs.push(section.ref);
      starts.push(offsets.length);
      for (const { word } of tokens) {
        offsets.push(length);
        parts.push(`${word} `);
        length += word.length + 1;
      }
    }
  }
  return { he: entry.he, en: entry.en, work: entry.work, workHe: entry.workHe, sefariaTitle: entry.sefariaTitle,
    scheme: entry.citationScheme ?? bookScheme, texts, refs,
    starts: Uint32Array.from(starts), offsets: Uint32Array.from(offsets), words: parts.join("") };
}

/** A dataset written by scripts/, ready to search. */
export function indexBook(dataset) {
  return { book: dataset.book, units: dataset.units.map((unit) => indexUnit(unit, dataset.citationScheme)) };
}

// The index of the last value in the ascending `values` that is <= target.
function lastAtMost(values, target) {
  let low = 0;
  let high = values.length;
  while (low < high) {
    const middle = (low + high) >> 1;
    if (values[middle] <= target) low = middle + 1;
    else high = middle;
  }
  return low - 1;
}

function segmentTokens(unit, index) {
  return tokenize(unit.texts[index]).map((token) => token.raw);
}

/** The printed words [from, to) of the unit's stream. */
function rawWords(unit, from, to) {
  const end = Math.min(to, unit.offsets.length);
  const out = [];
  for (let at = from; at < end; ) {
    const segment = lastAtMost(unit.starts, at);
    const words = segmentTokens(unit, segment).slice(at - unit.starts[segment], end - unit.starts[segment]);
    out.push(...words);
    at += words.length;
  }
  return out;
}

// A word the book prints without niqqud agrees with every vocalization.
function pointingAgrees(unit, start, pointed, firstIsExact) {
  if (!pointed.some(Boolean)) return true;
  const printed = rawWords(unit, start, start + pointed.length).map(pointedForm);
  return pointed.every((wanted, i) => {
    if (wanted === null || !hasMarks(printed[i])) return true;
    return i === 0 && !firstIsExact ? printed[i].endsWith(wanted) : printed[i] === wanted;
  });
}

/**
 * One unit's matches of a word or phrase: the exact ones by position, then those whose first word
 * carries a prefix, by that word's first appearance and then by position (find_with_prefix).
 */
function matchesIn(unit, query) {
  const needle = `${query.words.join(" ")} `;
  const { words, offsets } = unit;
  const exact = [];
  const prefixed = [];
  for (let at = words.indexOf(needle); at !== -1; at = words.indexOf(needle, at + 1)) {
    const wordStart = words.lastIndexOf(" ", at) + 1;
    const start = lastAtMost(offsets, wordStart);
    const isExact = wordStart === at;
    if (!isExact && !PREFIX.test(words.slice(wordStart, at))) continue;
    if (!pointingAgrees(unit, start, query.pointed, isExact)) continue;
    if (isExact) exact.push({ unit, start, kind: "exact" });
    else prefixed.push({ unit, start, kind: "withPrefix", first: words.slice(wordStart, at + query.words[0].length) });
  }
  const seen = new Map();
  const firstSeen = (word) => {
    if (!seen.has(word)) seen.set(word, words.indexOf(` ${word} `));
    return seen.get(word);
  };
  prefixed.sort((a, b) => firstSeen(a.first) - firstSeen(b.first) || a.start - b.start);
  return { exact, prefixed };
}

function serializeMatch(corpus, match, length, before, after) {
  const { unit, start } = match;
  const segment = lastAtMost(unit.starts, start);
  const ref = unit.refs[segment];
  const { fields, citation, citationEn, sefariaUrl } = cite(unit, ref);
  return {
    book: corpus.book,
    kind: match.kind,
    before: rawWords(unit, Math.max(0, start - before), start).join(" "),
    match: rawWords(unit, start, start + length).join(" "),
    after: rawWords(unit, start + length, start + length + after).join(" "),
    unit: { he: unit.he, en: unit.en },
    work: { he: unit.workHe, en: unit.work },
    ref: [...ref],
    ...fields,
    citation,
    citationEn,
    sefariaUrl,
    fullParagraph: unit.texts[segment],
  };
}

/**
 * The terms of a search box's text, or null when the server should answer it (it words the refusal).
 *
 * @param {string} raw
 */
export function parseQueries(raw) {
  const parts = raw.split(SEPARATORS).map((part) => part.trim()).filter(Boolean);
  if (!parts.length || parts.length > MAX_QUERIES) return null;
  const queries = parts.map((part) => {
    const tokens = HEBREW_LETTER.test(part) ? tokenize(part) : [];
    return {
      raw: part,
      words: tokens.map((token) => token.word),
      pointed: tokens.map((token) => (hasMarks(token.raw) ? pointedForm(token.raw) : null)),
    };
  });
  return queries.every((query) => query.words.length) ? queries : null;
}

const clamp = (value, fallback, low, high) => Math.max(low, Math.min(Number.isInteger(value) ? value : fallback, high));

/**
 * What GET /api/search answers for a book (search in app/search.py).
 *
 * @param {ReturnType<typeof indexBook>} corpus
 * @param {NonNullable<ReturnType<typeof parseQueries>>} queries
 * @param {{ before?: number, after?: number, limit?: number, offset?: number, unit?: string | null }} [options]
 */
export function search(corpus, queries, options = {}) {
  const before = clamp(options.before, DEFAULT_CONTEXT, 1, MAX_CONTEXT);
  const after = clamp(options.after, DEFAULT_CONTEXT, 1, MAX_CONTEXT);
  const limit = clamp(options.limit, DEFAULT_LIMIT, 1, MAX_LIMIT);
  const offset = Math.max(0, options.offset || 0);
  const scope = options.unit
    ? corpus.units.filter((u) => u.he === options.unit)
    : corpus.units;
  const groups = queries.map((query) => {
    const found = scope.map((unit) => matchesIn(unit, query));
    const exact = found.flatMap((f) => f.exact);
    const all = [...exact, ...found.flatMap((f) => f.prefixed)];
    return {
      query: query.raw,
      isPhrase: query.words.length > 1,
      total: all.length,
      exactTotal: exact.length,
      prefixTotal: all.length - exact.length,
      results: all.slice(offset, offset + limit).map((m) => serializeMatch(corpus, m, query.words.length, before, after)),
    };
  });
  return { before, after, groups };
}
