// Answers the page's searches from book datasets held on the device: inside the Android app, or saved by the website.
import { indexBook, parseQueries, search } from "./device-search.mjs";

/** The books the app carries: the ones render.yaml has the server search. */
export const DEVICE_BOOKS = [
  "kitzur-shulchan-arukh", "shulchan-arukh", "mishneh-torah", "mishnah-berurah", "sefer-hachinukh",
  "netivot-olam", "gevurot-hashem", "shemonah-kevatzim", "sefat-emet", "peninei-halakhah",
];

async function readDataset(response) {
  if (!response.ok) throw new Error(`the book answered ${response.status}`);
  return new Response(response.body.pipeThrough(new DecompressionStream("gzip"))).json();
}

/**
 * @param {typeof fetch} fetchFn Reads the app's own files.
 * @returns {(path: string, options?: { signal?: AbortSignal }) => Promise<Response> | null}
 *   null for what only the server answers.
 */
export function createDeviceAnswer(fetchFn) {
  // One book at a time: a phone has no room to hold them all, and a visitor searches one at a time.
  let held = { id: null, corpus: null };
  const load = (id) => {
    if (held.id !== id) {
      const corpus = fetchFn(`/books/${id}.gzdata`).then(readDataset).then(indexBook);
      held = { id, corpus };
      corpus.catch(() => {
        held = { id: null, corpus: null };
      });
    }
    return held.corpus;
  };

  return (path, options = {}) => {
    const url = new URL(path, "https://localhost");
    const params = url.searchParams;
    const id = params.get("book") ?? "kitzur-shulchan-arukh";
    if (url.pathname === "/api/books") return fetchFn("/offline-api/books.json");
    if (!DEVICE_BOOKS.includes(id)) return null;
    if (url.pathname === "/api/units") return fetchFn(`/offline-api/units-${id}.json`);
    if (url.pathname !== "/api/search" || params.get("lang") === "en") return null;
    const queries = parseQueries(params.get("q") ?? "");
    if (!queries) return null;
    const number = (name) => (params.has(name) ? Number(params.get(name)) : undefined);
    return load(id).then((corpus) => {
      options.signal?.throwIfAborted();
      const unit = params.get("unit");
      const body = search(corpus, queries, {
        unit,
        before: number("before"),
        after: number("after"),
        limit: number("limit"),
        offset: number("offset"),
      });
      return new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } });
    });
  };
}
