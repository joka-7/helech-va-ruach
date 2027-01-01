/*
 * Helech va-Ruach — frontend.
 *
 * Plain ES2020, no build step and no framework. The server does the matching
 * and returns the context window already sliced, so this file is only
 * concerned with asking, rendering, and the small interactions around a
 * result (copy, expand to full paragraph, language switching).
 *
 * The UI supports Hebrew, English and French (see i18n.js, loaded before
 * this file). The Talmud text itself -- KWIC context, the full paragraph,
 * and the citation -- is never translated; it stays in the original
 * Hebrew/Aramaic in every locale, same as פסוק לשם never translates a verse.
 */

(function () {
  "use strict";

  // Mobile browsers skip :active/tap-highlight rendering on pages with no
  // touch listeners (treated as passively scrollable) -- this one-time
  // no-op listener makes tap feedback on the footer icon links actually
  // render.
  document.addEventListener("touchstart", function () {}, { passive: true });

  var t = I18N.t;
  var plural = I18N.plural;

  var LOCALE_STORAGE_KEY = "helech-va-ruach:locale";
  var BOOK_STORAGE_KEY = "helech-va-ruach:book";

  var form = document.getElementById("search-form");
  var input = document.getElementById("q");
  var submit = document.getElementById("submit");
  var clearBtn = document.getElementById("clear");
  var results = document.getElementById("results");
  var toastEl = document.getElementById("toast");
  var wakingEl = document.getElementById("waking");
  var unitSelect = document.getElementById("unit");
  var unitField = document.getElementById("unit-field");
  var bookSelect = document.getElementById("book");
  var bookField = document.getElementById("book-field");
  var langSwitch = document.getElementById("lang-switch");
  var settingsBtn = document.getElementById("settings-btn");

  // A menu of the other apps in the header, one tap from anywhere. It copies the list in the
  // settings dialog each time it opens, so the apps and their translated names live in one place.
  (function wireAppSwitcher() {
    var button = document.getElementById("apps-btn");
    var menu = document.getElementById("apps-menu");
    // Each app's own logo, from its own address; an app whose logo is not there is listed without one.
    var ICON_PATHS = { "kavanu-yahad.vercel.app": "/icon-192.png" };
    function addIcon(entry) {
      var link = entry.querySelector("a");
      if (!link) return;
      var origin;
      try { origin = new URL(link.href).origin; } catch (err) { return; }
      var image = document.createElement("img");
      image.className = "apps-menu-icon";
      image.alt = "";
      image.width = 40;
      image.height = 40;
      image.loading = "lazy";
      image.src = origin + (ICON_PATHS[new URL(origin).hostname] || "/icons/app-icon.png");
      image.addEventListener("error", function () { image.remove(); });
      var text = document.createElement("span");
      text.className = "apps-menu-text";
      while (link.firstChild) text.appendChild(link.firstChild);
      link.appendChild(image);
      link.appendChild(text);
    }
    function close() {
      menu.hidden = true;
      button.setAttribute("aria-expanded", "false");
    }
    button.addEventListener("click", function () {
      if (!menu.hidden) { close(); return; }
      var list = menu.querySelector("ul");
      list.textContent = "";
      document.querySelectorAll("#settings-apps li").forEach(function (item) {
        if (menu.contains(item) || item.querySelector('a[href*="kach-mispar"]')) return; // not a study app
        var entry = item.cloneNode(true);
        addIcon(entry);
        list.appendChild(entry);
      });
      menu.hidden = false;
      button.setAttribute("aria-expanded", "true");
    });
    document.addEventListener("click", function (event) {
      if (!menu.hidden && !menu.contains(event.target) && !button.contains(event.target)) close();
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && !menu.hidden) { close(); button.focus(); }
    });
  })();
  var aiDialog = document.getElementById("ai-settings-dialog");

  var before = 5;
  var after = 5;

  // Batch size for both the initial search and each "show more" page --
  // matches the server's own default limit (app/search.py DEFAULT_LIMIT).
  var PAGE_SIZE = 50;

  var inFlight = null;

  // The current UI language, and enough state to redraw without a network
  // round-trip when it changes: the last successful search response (plus
  // the before/after/unit it was made with), the unit list (its
  // option labels are locale-dependent), and the footer's word/unit
  // totals.
  var locale = loadLocale();
  var currentView = "search"; // "search", "read" or "daily"
  var lastSearchData = null;
  var lastSearchQuery = ""; // the query that produced lastSearchData
  var searchShareBtn = document.getElementById("search-share");
  var searchToolsEl = document.getElementById("search-tools");
  var searchSaveBtn = document.getElementById("search-save");
  var searchDownloadBtn = document.getElementById("search-download");
  var searchSavedEl = document.getElementById("search-saved");
  var searchSavedPanel = document.getElementById("search-saved-panel");
  var searchTitleEl = document.getElementById("search-title");
  var searchAnswer = null; // the AI answer shown for the results on screen: {text, groups}
  var lastSnapshot = null;
  var lastUnits = null;

  // The books the API offers (GET /api/books), and which one is selected.
  // "" means the server's own default until the list arrives. unitsBook
  // is the book whose unit list was requested last, so a slower, older
  // response never overwrites a newer one.
  var lastBooks = null;
  var bookDefault = "";
  var selectedBook = loadStoredBook();
  var SEARCH_LANG_KEY = "helech-va-ruach:search-lang";
  var searchLangSwitch = document.getElementById("search-lang-switch");
  var searchLangField = document.getElementById("search-lang-field");
  var niqqudBox = document.getElementById("niqqud");
  var examplesBox = document.getElementById("examples");
  var unitsBook = null;

  function loadLocale() {
    try {
      var stored = localStorage.getItem(LOCALE_STORAGE_KEY);
      if (stored && I18N.isSupported(stored)) return stored;
    } catch (err) {
      /* private browsing / storage disabled -- fall through to the default */
    }
    return I18N.DEFAULT_LOCALE;
  }

  function loadStoredBook() {
    try {
      return localStorage.getItem(BOOK_STORAGE_KEY) || "";
    } catch (err) {
      return "";
    }
  }

  function saveBook(value) {
    try {
      localStorage.setItem(BOOK_STORAGE_KEY, value);
    } catch (err) {
      /* not remembered next visit; the picker still works */
    }
  }

  function saveLocale(value) {
    try {
      localStorage.setItem(LOCALE_STORAGE_KEY, value);
    } catch (err) {
      /* not persisted this session; the switcher still works */
    }
  }

  var DIR = { he: "rtl", en: "ltr", fr: "ltr" };

  // --- Small helpers -----------------------------------------------------

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  // The credit lines under a page sit behind one "credits" button instead of showing as open text.
  function creditsFold(className) {
    var fold = el("details", className);
    fold.appendChild(el("summary", null, t(locale, "footer.creditsTitle")));
    return fold;
  }

  function pageCredits(page) {
    var fold = page.querySelector(".credit-fold");
    if (!fold) {
      fold = creditsFold("credit-fold");
      page.appendChild(fold);
    }
    return fold;
  }

  /*
   * A run of Hebrew/Aramaic text (a citation, the search term itself)
   * embedded inside a page that may currently be laid out left-to-right.
   * Isolating it keeps the bidi algorithm from reordering it around
   * neighbouring punctuation -- without this, a citation like "ברכות ה."
   * can render with the period on the wrong side once the page itself is
   * ltr for en/fr.
   */
  function hebrewSpan(tag, className, text) {
    var node = el(tag, className, text);
    node.setAttribute("dir", "rtl");
    return node;
  }

  function toast(message, duration) {
    toastEl.textContent = message;
    // Raised again each time, and after this tap is over, so that it stands above a window that opened meanwhile.
    if (toastEl.showPopover) setTimeout(function () {
      if (toastEl.matches(":popover-open")) toastEl.hidePopover();
      toastEl.showPopover();
    }, 0);
    toastEl.classList.add("show");
    clearTimeout(toast.timer);
    toast.timer = setTimeout(function () {
      toastEl.classList.remove("show");
    }, duration || 1900);
  }

  // Unit/work names switch with the locale using the English name
  // already carried on every match and in /api/units. There's no
  // separate set of French names, so French falls back to English rather
  // than leaving just this one label in Hebrew.
  function localizedName(he, en) {
    return locale === "he" ? he : (en || he);
  }

  // Free hosts sleep the server when idle; show a notice only once a request
  // has been pending a couple of seconds, so it never flashes on a normal
  // warm response. Reference-counted since the initial page load fires two
  // requests (health + unit list) at once.
  var WAKE_DELAY_MS = 2500;
  var wakeTimer = null;
  var wakingRefs = 0;

  function armWaking() {
    wakingRefs++;
    if (wakingRefs === 1) {
      wakeTimer = setTimeout(function () { wakingEl.hidden = false; }, WAKE_DELAY_MS);
    }
    var disarmed = false;
    return function disarmWaking() {
      if (disarmed) return;
      disarmed = true;
      wakingRefs = Math.max(0, wakingRefs - 1);
      if (wakingRefs === 0) {
        clearTimeout(wakeTimer);
        wakingEl.hidden = true;
      }
    };
  }

  // --- Talking to the API --------------------------------------------------

  /*
   * fetch, but patient about a sleeping backend.
   *
   * On the free plan the API sleeps after 15 idle minutes and takes up to a
   * minute to come back. The page is served from a CDN and so paints long
   * before that, and the request that arrives meanwhile does not simply wait:
   * whatever sits in front of the API answers first, with a gateway error or a
   * dropped connection, well before the app itself is up. Retrying is what
   * turns that into the wait it looks like it should be -- the caller's promise
   * stays pending, so the "waking the server" notice stays up and the request
   * completes on its own once the API answers.
   *
   * Only transport failures and gateway statuses are retried. A 4xx is the API
   * itself talking (a bad query, a missing key) and is returned as-is.
   */
  var WAKE_RETRY_BUDGET_MS = 90000;
  var WAKE_RETRY_STEPS_MS = [1000, 2000, 3000, 5000, 5000, 8000];
  var GATEWAY_STATUSES = [502, 503, 504];
  // A 503 with code "memory" means the server is awake but short of memory: a
  // couple of short retries (the server already waited for room itself), then
  // the caller shows the "busy" message with the chance to try again.
  var BUSY_RETRY_STEPS_MS = [3000, 6000];

  // The translated text for an API error's code, or undefined if there is none.
  function codeMessage(body) {
    var key = body && body.code ? "error.code." + body.code : null;
    var text = key && t(locale, key);
    return text && text !== key ? text : undefined;
  }

  function setWakingMessage(key) {
    var node = wakingEl.querySelector("[data-i18n]");
    node.setAttribute("data-i18n", key);
    node.textContent = t(locale, key);
  }

  function isBusyResponse(response) {
    if (response.status !== 503) return Promise.resolve(false);
    return response.clone().json().then(function (body) {
      return body.code === "memory";
    }, function () { return false; });
  }

  // --- Saving for use with no network ------------------------------------------
  // Nothing is saved without the visitor's tap. The settings list the books, to save one with all its
  // pages (and, by a checkbox, its commentaries and English); the reader can save the book it shows;
  // the first visit points once to the settings. A saved book is the API's own answers, kept by
  // static/offline-store.js, and opened from there before the API is asked.
  var offlineStore = window.OfflineStore
    ? window.OfflineStore.create("helech-va-ruach-offline-v1", function (path) { return networkFetch(path, {}); })
    : null;

  // Books saved for searching with no connection (static/saved-search.mjs). The Android app carries its own.
  var canSaveSearch = !window.DEVICE_ANSWER && typeof caches !== "undefined" && typeof DecompressionStream === "function";
  var savedSearch = null;
  function loadSavedSearch() {
    if (!savedSearch) {
      savedSearch = import("/saved-search.mjs").then(function (module) {
        var search = module.createSavedSearch(function (path) { return networkFetch(path, {}); });
        search.sizes = module.SAVABLE;
        return search;
      });
      savedSearch.catch(function () { savedSearch = null; });
    }
    return savedSearch;
  }
  function searchSaved(path, options) {
    if (!canSaveSearch) return null;
    return loadSavedSearch()
      .then(function (search) { return search.answer(path, options); })
      .catch(function () { return null; });
  }

  // What is saved on this device comes before the server (static/saved-first.js).
  var savedFirst = window.SavedFirst
    ? window.SavedFirst.create({
      store: offlineStore,
      network: networkFetch,
      device: searchSaved,
      apiBase: window.API_BASE,
      gatewayStatuses: GATEWAY_STATUSES,
    })
    : networkFetch;

  function apiFetch(path, options) {
    // The Android app answers from the books it carries; null means this is for the server.
    var held = window.DEVICE_ANSWER ? window.DEVICE_ANSWER(path, options || {}) : null;
    return held || savedFirst(path, options);
  }

  // `onTrouble`, if given, is called each time a try fails and another is coming.
  function networkFetch(path, options, onTrouble) {
    options = options || {};
    // With no connection at all there is no server to wake: fail now rather than retry.
    if (navigator.onLine === false && (window.PAGE_ORIGIN || !/^(localhost|127\.0\.0\.1)$/.test(location.hostname))) {
      return Promise.reject(codedError("offline"));
    }
    // A POST can have a cost on the far side (POST /api/analyze spends a model
    // call), so it gets one retry to cover a dropped connection, not a full
    // wake's worth.
    var maxAttempts = (options.method || "GET").toUpperCase() === "GET"
      ? WAKE_RETRY_STEPS_MS.length + 1
      : 2;
    var deadline = Date.now() + WAKE_RETRY_BUDGET_MS;

    function attempt(n) {
      return fetch(window.API_BASE + path, options).then(function (response) {
        if (GATEWAY_STATUSES.indexOf(response.status) === -1) return response;
        return isBusyResponse(response).then(function (busy) {
          return busy ? retryBusy(0, response) : retryOr(n, response, null);
        });
      }, function (error) {
        // The caller aborted (a superseded search) -- not a failure to retry.
        if (error && error.name === "AbortError") throw error;
        return retryOr(n, null, error);
      });
    }

    function retryBusy(n, response) {
      if (n >= BUSY_RETRY_STEPS_MS.length || (options.method || "GET").toUpperCase() !== "GET") {
        setWakingMessage("waking.message");
        return response;
      }
      if (options.signal && options.signal.aborted) throw new Error("aborted");
      setWakingMessage("busy.message");
      return new Promise(function (resolve) { setTimeout(resolve, BUSY_RETRY_STEPS_MS[n]); })
        .then(function () { return fetch(window.API_BASE + path, options); })
        .then(function (next) {
          return isBusyResponse(next).then(function (busy) {
            if (busy) return retryBusy(n + 1, next);
            setWakingMessage("waking.message");
            return next;
          });
        });
    }

    function retryOr(n, response, error) {
      var waitMs = WAKE_RETRY_STEPS_MS[n] || WAKE_RETRY_STEPS_MS[WAKE_RETRY_STEPS_MS.length - 1];
      if (n + 1 >= maxAttempts || Date.now() + waitMs > deadline) {
        if (response) return response;
        throw error;
      }
      if (options.signal && options.signal.aborted) throw new Error("aborted");
      if (onTrouble) onTrouble();
      return new Promise(function (resolve) { setTimeout(resolve, waitMs); })
        .then(function () { return attempt(n + 1); });
    }

    return attempt(0).catch(function (error) {
      // fetch rejects with a TypeError, in the browser's own English, when nothing answered.
      if (!(error instanceof TypeError)) throw error;
      throw codedError(navigator.onLine === false ? "offline" : "unreachable");
    });
  }

  // --- Stepper controls ----------------------------------------------------

  function wireStepper(containerId, min, max, onChange) {
    var container = document.getElementById(containerId);
    var output = container.querySelector(".stepper-value");
    var value = parseInt(output.textContent, 10);

    container.querySelectorAll(".stepper-btn").forEach(function (button) {
      button.addEventListener("click", function () {
        var step = parseInt(button.dataset.step, 10);
        value = Math.max(min, Math.min(max, value + step));
        output.textContent = String(value);
        onChange(value);
      });
    });
  }

  wireStepper("stepper-before", 1, 50, function (v) { before = v; });
  wireStepper("stepper-after", 1, 50, function (v) { after = v; });

  // --- Rendering -----------------------------------------------------------

  function copyButton(result) {
    var button = el("button", "copy", t(locale, "copy.button"));
    button.type = "button";

    button.addEventListener("click", function () {
      var quote = result.before + " " + result.match + " " + result.after;
      var payload = '"...' + quote.trim() + '..." (' + result.citation + ")";

      function done() {
        button.textContent = t(locale, "copy.done");
        button.classList.add("done");
        toast(t(locale, "copy.toastCopied"));
        setTimeout(function () {
          button.textContent = t(locale, "copy.button");
          button.classList.remove("done");
        }, 1900);
      }

      function legacyCopy() {
        var area = document.createElement("textarea");
        area.value = payload;
        area.setAttribute("readonly", "");
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        try {
          document.execCommand("copy");
          done();
        } catch (err) {
          toast(t(locale, "copy.toastFailed"));
        }
        document.body.removeChild(area);
      }

      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(payload).then(done, legacyCopy);
      } else {
        legacyCopy();
      }
    });

    return button;
  }

  // Hands the address of what is on screen to the OS share sheet, or copies it. The
  // address already holds the page or the search (#/daf/..., #q=...), so opening it
  // shows the same thing.
  function shareLink(url, title) {
    function copied() {
      toast(t(locale, "share.linkCopied"));
    }
    function copy() {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(copied, function () {
          toast(t(locale, "copy.toastFailed"));
        });
        return;
      }
      var area = document.createElement("textarea");
      area.value = url;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      try {
        document.execCommand("copy");
        copied();
      } catch (err) {
        toast(t(locale, "copy.toastFailed"));
      }
      document.body.removeChild(area);
    }
    if (navigator.share) {
      navigator.share({ title: title, url: url }).catch(function (err) {
        if (err && err.name === "AbortError") return; // the visitor cancelled the share sheet
        copy();
      });
    } else {
      copy();
    }
  }

  function pageUrl(hash) {
    // The Android app's own address is not one anybody else can open (mobile/src/native.js).
    return (window.PAGE_ORIGIN || location.origin) + location.pathname + hash;
  }

  /*
   * Hands the result off to whatever the OS offers to share text with
   * (Messages, WhatsApp, Mail, …) via the Web Share API. Browsers without it
   * (most desktop browsers) fall back to the same clipboard copy the Copy
   * button does, so the action is never a dead end -- just a slower one.
   */
  function shareButton(result) {
    var button = el("button", "copy", t(locale, "share.button"));
    button.type = "button";

    button.addEventListener("click", function () {
      var quote = result.before + " " + result.match + " " + result.after;
      var payload = '"...' + quote.trim() + '..." (' + result.citation + ")";

      function legacyCopy() {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(payload).then(function () {
            toast(t(locale, "copy.toastCopied"));
          }, function () {
            toast(t(locale, "copy.toastFailed"));
          });
          return;
        }
        var area = document.createElement("textarea");
        area.value = payload;
        area.setAttribute("readonly", "");
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        try {
          document.execCommand("copy");
          toast(t(locale, "copy.toastCopied"));
        } catch (err) {
          toast(t(locale, "copy.toastFailed"));
        }
        document.body.removeChild(area);
      }

      if (navigator.share) {
        navigator.share({ text: payload }).catch(function (err) {
          if (err && err.name === "AbortError") return; // the visitor cancelled the share sheet
          legacyCopy();
        });
      } else {
        legacyCopy();
      }
    });

    return button;
  }

  // --- AI-connections selection --------------------------------------------
  //
  // Opt-in: every result card carries its own checkbox (see resultCard),
  // none checked by default. Only cards actually rendered on screen can be
  // selected at all -- there's no "select everything, including results not
  // yet loaded" shortcut, so what gets sent to the AI is always exactly what
  // the visitor can see and has chosen. Capped at SELECTION_CAP total across
  // every group, matching app/ai.py's own per-request prompt-size caps.
  var SELECTION_CAP = 15;

  function createSelection() {
    var byQuery = {}; // query -> array of result refs, insertion order
    var order = []; // query insertion order, so groups() has a stable shape
    var listeners = [];

    function count() {
      var total = 0;
      for (var q in byQuery) total += byQuery[q].length;
      return total;
    }

    var api = {
      toggle: function (query, result, checked) {
        var arr = byQuery[query];
        if (!arr) {
          arr = byQuery[query] = [];
          order.push(query);
        }
        var idx = arr.indexOf(result);
        if (checked && idx === -1) {
          if (count() >= SELECTION_CAP) return false; // cap reached, not applied
          arr.push(result);
        } else if (!checked && idx !== -1) {
          arr.splice(idx, 1);
        }
        listeners.forEach(function (fn) { fn(); });
        return true;
      },
      isSelected: function (query, result) {
        var arr = byQuery[query];
        return !!arr && arr.indexOf(result) !== -1;
      },
      count: count,
      groups: function () {
        return order
          .map(function (q) { return { query: q, results: byQuery[q].slice() }; })
          .filter(function (g) { return g.results.length > 0; });
      },
      onChange: function (fn) { listeners.push(fn); },
    };
    return api;
  }

  // A link from a search result to its place in the reader, at its section. A unit
  // numbered by one running number is read SECTIONS_PER_BLOCK sections to a page.
  var SECTIONS_PER_BLOCK = 50;

  function readerLink(result) {
    var page = result.chapter != null ? result.chapter : Math.floor((result.section - 1) / SECTIONS_PER_BLOCK) + 1;
    var position = { book: result.book, unit: result.unit.he, page: page };
    var link = el("a", "copy", t(locale, "reader.openInReader"));
    link.href = readerHash(position);
    link.addEventListener("click", function (event) {
      event.preventDefault();
      openReader(position, true, result.ref);
    });
    return link;
  }

  // Outside Hebrew, the English of the section a match is in, under the match, taken from its
  // page's translation by ref; a page without one leaves the card as it was.
  function resultTranslation(result) {
    if (result.lang === "en" || textLang() !== "en") return null;
    var node = el("p", "card-translation");
    node.lang = "en";
    node.setAttribute("dir", "ltr");
    node.hidden = true;
    var page = result.chapter != null ? result.chapter : Math.floor((result.section - 1) / SECTIONS_PER_BLOCK) + 1;
    var ref = result.ref.join(".");
    pageTranslation(result.book, result.unit.he, page).then(function (loaded) {
      var found = loaded.sections.find(function (section) { return section.ref.join(".") === ref; });
      if (!found) return;
      node.textContent = found.text;
      node.appendChild(el("span", "card-translation-credit", t(locale, "result.translationBy", { license: loaded.license || "" })));
      node.hidden = false;
    }).catch(function () { /* the Hebrew stands alone */ });
    return node;
  }

  function resultCard(result, query, selection) {
    var card = el("article", "card");

    var head = el("div", "card-head");
    var book = bookById(result.book);
    if (book && lastBooks.length > 1) {
      head.appendChild(el("span", "badge", localizedName(book.he, book.en)));
    }
    // A book of one part is named like that part: the badge above already says it.
    if (!(book && lastBooks.length > 1 && result.unit.he === book.he)) {
      head.appendChild(el("span", "badge badge-unit", localizedName(result.unit.he, result.unit.en)));
    }
    head.appendChild(hebrewSpan("span", "badge", result.citation));
    var kindLabel = t(locale, result.kind === "exact" ? "matchKind.exact" : "matchKind.withPrefix");
    if (result.lang !== "en") head.appendChild(el("span", "badge", kindLabel));
    card.appendChild(head);

    var kwic = el("p", "kwic");
    kwic.setAttribute("dir", result.lang === "en" ? "ltr" : "rtl");
    if (result.lang === "en") kwic.lang = "en";
    if (result.before) kwic.appendChild(el("span", "context", result.before + " "));
    kwic.appendChild(el("span", "match", result.match));
    if (result.after) kwic.appendChild(el("span", "context", " " + result.after));
    card.appendChild(kwic);

    var translation = resultTranslation(result);
    if (translation) card.appendChild(translation);

    var details = document.createElement("details");
    details.className = "paragraph";
    var summary = document.createElement("summary");
    summary.textContent = t(locale, "result.showFullParagraph");
    details.appendChild(summary);
    details.appendChild(hebrewSpan("p", "paragraph-text", result.fullParagraph));
    card.appendChild(details);

    var foot = el("div", "card-foot");
    foot.appendChild(copyButton(result));
    foot.appendChild(shareButton(result));
    foot.appendChild(readerLink(result));
    // Same row, same size, as copy/Sefaria above -- a third pill-shaped
    // control rather than a separate label sitting above the card, which
    // read as unrelated to this card's own actions.
    var selectBtn = el("label", "copy select-ai");
    var checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.className = "select-ai-checkbox";
    checkbox.checked = selection.isSelected(query, result);
    if (checkbox.checked) selectBtn.classList.add("checked");
    checkbox.addEventListener("change", function () {
      var ok = selection.toggle(query, result, checkbox.checked);
      if (!ok) {
        checkbox.checked = false; // reverted -- the cap was already reached
        toast(t(locale, "connections.selectionCapToast", { n: SELECTION_CAP }));
      }
      selectBtn.classList.toggle("checked", checkbox.checked);
    });
    selectBtn.appendChild(checkbox);
    selectBtn.appendChild(document.createTextNode(t(locale, "connections.selectForAi")));
    foot.appendChild(selectBtn);
    card.appendChild(foot);

    return card;
  }

  function renderGroup(group, snapshot, selection) {
    if (!group.total) {
      return notice(
        t(locale, "result.empty.title", { query: group.query }),
        t(locale, "result.empty.body")
      );
    }

    var section = el("section", "group");
    var head = el("div", "group-head");
    head.appendChild(hebrewSpan("h3", "group-title", group.query));
    var countLabel = el("span", "group-count");
    head.appendChild(countLabel);
    section.appendChild(head);
    section.appendChild(searchLinks(group.query));

    var prefixTag = null;
    if (group.prefixTotal > 0) {
      var breakdown = el("p", "group-breakdown");
      var exactSpan = el("span", "tag-exact", t(locale, "matchKind.exactTag", { n: I18N.formatNumber(locale, group.exactTotal) }));
      var prefixSpan = el("button", "tag-prefix tag-link", t(locale, "matchKind.withPrefixTag", { n: I18N.formatNumber(locale, group.prefixTotal) }));
      prefixSpan.type = "button";
      prefixSpan.addEventListener("click", openPrefixResults);
      prefixTag = prefixSpan;
      breakdown.appendChild(exactSpan);
      breakdown.appendChild(document.createTextNode(" · "));
      breakdown.appendChild(prefixSpan);
      section.appendChild(breakdown);
    }

    var list = el("div", "group-results");
    section.appendChild(list);
    // Tracked across both this initial batch and every later "show more"
    // page (they share this object by reference), so the divider lands in
    // the right place even when a page happens to straddle the exact/
    // with-prefix boundary -- matches are already sorted exact-first, but
    // that boundary can fall in the middle of any page, not just the first.
    var kindSoFar = { last: null };
    appendResults(list, group.results, kindSoFar, group.query, selection);

    var shownCount = group.results.length; // in the main list
    var prefixShown = 0; // in the with-a-prefix list that its tag opens
    var scope = { limit: group.total }; // how far the main list may run
    var prefixSection = null;
    var moreWrap = null;

    function updateCountLabel() {
      var shown = shownCount + prefixShown;
      countLabel.textContent = shown < group.total
        ? t(locale, "result.showingOf", { shown: I18N.formatNumber(locale, shown), totalPhrase: plural(locale, "result.total", group.total) })
        : plural(locale, "result.total", group.total);
    }
    updateCountLabel();

    if (shownCount < group.total) {
      moreWrap = moreButton(group, snapshot, list, kindSoFar, selection, {
        get shownCount() { return shownCount; },
        get limit() { return scope.limit; },
        addShown: function (n) { shownCount += n; updateCountLabel(); },
      });
      section.appendChild(moreWrap);
    }

    // The tag of the matches with a prefix letter jumps to them. They come after every exact match,
    // which can be thousands of cards away, so they open as a list of their own below, from where
    // they start, and the main list stops short of them.
    function openPrefixResults() {
      var existing = prefixSection || list.querySelector(".group-subheading");
      if (existing) {
        existing.scrollIntoView({ block: "start", behavior: "smooth" });
        return;
      }
      prefixTag.disabled = true;
      loadPage(group, snapshot, group.exactTotal, PAGE_SIZE).then(function (page) {
        scope.limit = group.exactTotal;
        if (moreWrap) moreWrap.refresh();
        prefixSection = el("div", "group-prefix");
        prefixSection.appendChild(el("h4", "group-subheading", t(locale, "matchKind.withPrefix")));
        var prefixList = el("div", "group-results");
        prefixSection.appendChild(prefixList);
        appendResults(prefixList, page.results, { last: "withPrefix" }, group.query, selection);
        prefixShown += page.results.length;
        updateCountLabel();
        if (prefixShown < group.prefixTotal) prefixSection.appendChild(prefixMoreButton(prefixList));
        section.appendChild(prefixSection);
        prefixSection.scrollIntoView({ block: "start", behavior: "smooth" });
      }).catch(function () {
        prefixTag.disabled = false;
        toast(t(locale, "more.error"));
      });
    }

    function prefixMoreButton(prefixList) {
      var wrap = el("div", "more-wrap");
      var button = el("button", "more");
      button.type = "button";
      wrap.appendChild(button);
      function remaining() { return group.prefixTotal - prefixShown; }
      function setLabel() {
        button.disabled = false;
        button.textContent = t(locale, "more.button", { n: I18N.formatNumber(locale, Math.min(PAGE_SIZE, remaining())) });
      }
      setLabel();
      button.addEventListener("click", function () {
        button.disabled = true;
        button.textContent = t(locale, "more.loading");
        loadPage(group, snapshot, group.exactTotal + prefixShown, Math.min(PAGE_SIZE, remaining())).then(function (page) {
          appendResults(prefixList, page.results, { last: "withPrefix" }, group.query, selection);
          prefixShown += page.results.length;
          updateCountLabel();
          if (remaining() <= 0) wrap.remove();
          else setLabel();
        }).catch(function () {
          button.disabled = false;
          button.textContent = t(locale, "more.error");
        });
      });
      return wrap;
    }

    return section;
  }

  // Appends result cards to `list`, inserting a subheading exactly where
  // the list crosses from exact matches into with-prefix ones -- otherwise
  // the two kinds run together with nothing but each card's own small badge
  // to tell them apart, even though the breakdown line above already
  // promises they're two distinct groups. `query`/`selection` let each
  // card's own AI-selection checkbox (see resultCard) participate in the
  // same selection regardless of whether it came from the initial page or
  // a later "show more" page.
  function appendResults(list, results, kindSoFar, query, selection) {
    results.forEach(function (result) {
      if (kindSoFar.last === "exact" && result.kind === "withPrefix") {
        list.appendChild(el("h4", "group-subheading", t(locale, "matchKind.withPrefix")));
      }
      list.appendChild(resultCard(result, query, selection));
      kindSoFar.last = result.kind;
    });
  }

  // A group's own "show more": re-searches the same single term with a
  // growing `offset` and appends the next page, rather than being stuck
  // with whatever the original search's `limit` capped at -- a common word
  // like אביי or רבא has thousands of hits, far past any first page.
  // One page of a single term's matches from `offset`, as the group the server answers with.
  function loadPage(group, snapshot, offset, limit) {
    var params = new URLSearchParams({
      q: group.query,
      before: String(snapshot.before),
      after: String(snapshot.after),
      offset: String(offset),
      limit: String(limit),
    });
    if (snapshot.unit) params.set("unit", snapshot.unit);
    if (snapshot.book) params.set("book", snapshot.book);
    if (snapshot.lang === "en") params.set("lang", "en");
    return apiFetch("/api/search?" + params.toString())
      .then(function (response) { return response.json(); })
      .then(function (data) { return data.groups[0]; });
  }

  function moreButton(group, snapshot, list, kindSoFar, selection, state) {
    var wrap = el("div", "more-wrap");
    var button = el("button", "more");
    button.type = "button";
    wrap.appendChild(button);

    function remaining() {
      return state.limit - state.shownCount;
    }
    function setLabel() {
      button.disabled = false;
      button.textContent = t(locale, "more.button", { n: I18N.formatNumber(locale, Math.min(PAGE_SIZE, remaining())) });
    }
    setLabel();

    // After the main list has been cut short (the matches with a prefix opened below it).
    wrap.refresh = function () {
      if (remaining() <= 0) wrap.remove();
      else setLabel();
    };

    button.addEventListener("click", function () {
      button.disabled = true;
      button.textContent = t(locale, "more.loading");
      loadPage(group, snapshot, state.shownCount, Math.min(PAGE_SIZE, remaining()))
        .then(function (page) {
          appendResults(list, page.results, kindSoFar, group.query, selection);
          state.addShown(page.results.length);
          wrap.refresh();
        })
        .catch(function () {
          button.disabled = false;
          button.textContent = t(locale, "more.error");
        });
    });

    return wrap;
  }

  function notice(title, body, className) {
    var box = el("div", className || "empty");
    box.appendChild(el("strong", null, title));
    box.appendChild(document.createTextNode(body));
    return box;
  }

  function errorMessage(error) {
    if (error.code === "offline") return t(locale, "error.offlineHint");
    return error.code === "unreachable" ? t(locale, "error.unreachable") : error.message;
  }

  // What went wrong with a request; with no connection, also a way to what can be kept on the device.
  function errorNotice(error) {
    var offline = error.code === "offline";
    var box = notice(t(locale, offline ? "error.offline" : "error.title"), errorMessage(error), "error");
    if (offline && !offlineSection.hidden) {
      var open = el("button", "copy error-offline", t(locale, "offline.whatHeading"));
      open.type = "button";
      open.addEventListener("click", function () {
        openAiSettings();
        offlineSection.scrollIntoView({ block: "start" });
      });
      box.appendChild(open);
    }
    return box;
  }

  // --- AI settings: bring-your-own-key (BYOK) -----------------------------
  //
  // The provider/model/key picker itself is a mounted React island (see
  // frontend/src/main.tsx -> static/vendor/model-picker/) -- the same
  // <ModelPicker> every other app on this framework renders, so this
  // section only bridges the two sides of that boundary:
  //   - imports frontend/src/browserAi.ts's small build on demand to ask
  //     whether the visitor has a key of their own, and if so has it run the
  //     analysis straight from this browser (requestAnalysis);
  //   - forwards a locale switch into the island (see setLocale below).
  // Keys the visitor adds live only in this browser's localStorage and go
  // only to the AI vendor itself, never to this app's server: the server
  // builds the prompt (POST /api/analyze/prompt) and the browser sends it
  // (see app/ai.py's module docstring / README's "AI connections" section).
  // The server holds no AI key of its own: without the visitor's key, the
  // "ask an external AI" links are the way to an answer.

  var LOCALE_CHANGED_EVENT = "helech-va-ruach:locale-changed";

  function postAnalyzeRequest(path, payload) {
    return apiFetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }).then(function (response) {
      return response.json().then(function (result) {
        if (!response.ok) {
          var err = new Error(result.error || "");
          err.code = result.code;
          throw err;
        }
        return result;
      });
    });
  }

  /* One analysis turn, run in this browser on the visitor's own key;
   * resolves to the answer text. The server only builds the prompt. Rejects
   * with an Error carrying `.code` (see analysisErrorMessage). */
  function requestAnalysis(groups, history) {
    var payload = { locale: locale, groups: groups };
    if (history) payload.history = history;
    return loadBrowserAi().then(function (browserAi) {
      if (!browserAi.hasOwnKey()) throw codedError("no_credential");
      return postAnalyzeRequest("/api/analyze/prompt", payload)
        .then(function (prompt) {
          return browserAi.completeAnalysis(prompt);
        });
    });
  }

  /* One free-chat turn, on the visitor's own key, like requestAnalysis. */
  function requestChat(page, selection, history) {
    var payload = { locale: locale, history: history };
    if (page) payload.page = page;
    if (selection) payload.selection = selection;
    return loadBrowserAi().then(function (browserAi) {
      if (!browserAi.hasOwnKey()) throw codedError("no_credential");
      return postAnalyzeRequest("/api/chat/prompt", payload)
        .then(function (prompt) { return browserAi.completeAnalysis(prompt); });
    });
  }

  function codedError(code, message) {
    var err = new Error(message || code);
    err.code = code;
    return err;
  }

  /* Small (no React) and only needed once an analysis runs, so it's
   * imported then rather than shipped with the page. */
  var browserAiModule = null;
  function loadBrowserAi() {
    browserAiModule = browserAiModule || import("/vendor/model-picker/browser-ai.js").catch(function (err) {
      browserAiModule = null; // a failed load (offline) is retried next time
      if (!(err instanceof TypeError)) throw err;
      throw codedError(navigator.onLine === false ? "offline" : "unreachable"); // not the browser's own English
    });
    return browserAiModule;
  }

  /* `t` answers its own key for a missing string, so an unknown code
   * falls back to the generic message instead of showing that key. */
  function analysisErrorMessage(err, fallbackKey) {
    if (err && err.code === "offline") return t(locale, "error.offline");
    if (err && err.code === "unreachable") return t(locale, "error.unreachable");
    var key = "connections.error.code." + (err && err.code);
    var message = err && err.code ? t(locale, key) : key;
    return message === key ? t(locale, fallbackKey) : message;
  }

  // The <ModelPicker> island (~180KB gzipped: React + ReactDOM, bundled --
  // see frontend/vite.config.ts) is loaded on first open of this dialog,
  // not up front with the rest of the page. Most visitors just search the
  // Talmud and never touch AI settings at all; shipping that weight to
  // every one of them for a rarely-opened panel would undercut the exact
  // thing this app is otherwise careful about (see README's "no build
  // step" quick start -- the *page* stays light even though this one
  // widget now has a build step of its own).
  var modelPickerLoadStarted = false;
  function ensureModelPickerLoaded() {
    if (modelPickerLoadStarted) return;
    modelPickerLoadStarted = true;
    var link = document.createElement("link");
    link.rel = "stylesheet";
    link.href = "/vendor/model-picker/main.css";
    document.head.appendChild(link);
    var script = document.createElement("script");
    script.type = "module";
    script.src = "/vendor/model-picker/main.js";
    document.body.appendChild(script);
  }

  // From the top each time: a window opens where it was last scrolled to. Who wants a part of it scrolls there next.
  function openAiSettings() {
    if (drive) drive.preload();
    ensureModelPickerLoaded();
    showKeyCount();
    if (typeof aiDialog.showModal === "function") {
      aiDialog.showModal();
    } else {
      aiDialog.setAttribute("open", ""); // very old browser: falls back to non-modal
    }
    aiDialog.scrollTop = 0;
  }

  settingsBtn.addEventListener("click", openAiSettings);

  document.getElementById("settings-explain-toggle").addEventListener("change", function (event) {
    aiDialog.classList.toggle("show-explain", event.target.checked);
  });

  var aiSection = document.getElementById("ai-section");

  // From a place that lacks a key: straight to where one is added.
  function openAiKeys() {
    openAiSettings();
    aiSection.open = true;
    aiSection.scrollIntoView({ block: "start" });
  }

  function aiKeysButton() {
    var button = el("button", "connections-settings-link", t(locale, "aiSettings.openButton"));
    button.type = "button";
    button.addEventListener("click", openAiKeys);
    return button;
  }

  // How many keys are saved, or the free chat chosen instead, beside the folded screen. That screen is the island's and saves by itself,
  // so they are counted when the dialog opens and when the screen is folded or opened.
  function savedKeyCount() {
    var count = 0;
    try {
      JSON.parse(localStorage.getItem("helech-va-ruach:ai-config")).providers.forEach(function (provider) {
        count += provider.provider === "ollama" ? 1 : provider.apiKeys.length;
      });
    } catch (err) {
      /* nothing saved, or storage blocked */
    }
    return count;
  }

  function showKeyCount() {
    var count = savedKeyCount();
    var free = loadExternalChatFavorite();
    var key = count > 1 ? "aiSettings.keysMany" : count ? "aiSettings.keysOne" : free ? "aiSettings.keysFree" : "aiSettings.keysNone";
    document.getElementById("ai-keys-count").textContent = t(locale, key, { n: count, name: free && free.name });
  }
  aiSection.addEventListener("toggle", showKeyCount);
  window.addEventListener(LOCALE_CHANGED_EVENT, showKeyCount);

  // --- External AI fallback ------------------------------------------------
  //
  // No key configured at all (server or BYOK), or the request came back
  // blocked/exhausted -- rather than a dead end, hand the same question to a
  // free, public AI chat product in a new tab. No key, no backend call: the
  // question is copied to the clipboard (since a target site's prefill
  // parameter is an unofficial, unstable convention that might not land the
  // text) and the site opens ready to paste it in.

  // ids match modeldispatcher-browser-agent's own ExternalChatProviderId
  // exactly ("gemini" = AI Mode, "geminiApp" = the real app -- not the more
  // obvious naming) since the AI settings dialog's favorite picker (the
  // mounted <ModelPicker> island) stores a favorite under those same ids;
  // loadExternalChatFavorite() below reads that value straight out of this
  // list, so a mismatch here would silently point "ask my favorite" at the
  // wrong product.
  var EXTERNAL_CHAT_PROVIDERS = [
    {
      id: "chatgpt", name: "ChatGPT", homeUrl: "https://chatgpt.com/",
      buildUrl: function (q) { return "https://chatgpt.com/?" + new URLSearchParams({ q: q, hints: "search" }); },
    },
    {
      id: "claude", name: "Claude", homeUrl: "https://claude.ai/new",
      buildUrl: function (q) { return "https://claude.ai/new?" + new URLSearchParams({ q: q }); },
    },
    {
      id: "gemini", name: "Google AI Mode", homeUrl: "https://www.google.com/",
      buildUrl: function (q) { return "https://www.google.com/search?" + new URLSearchParams({ q: q, udm: "50" }); },
    },
    {
      // The actual Gemini app -- gemini.google.com has no known prefill
      // parameter (unlike ChatGPT/Claude above), so this one has no
      // buildUrl; externalChatLinks still copies the question to the
      // clipboard first so it's ready to paste once the app opens. Not to
      // be confused with Google Search's "AI Mode" above, which *is*
      // pre-fillable but is a different product from Gemini itself.
      id: "geminiApp", name: "Gemini", homeUrl: "https://gemini.google.com/app", buildUrl: null,
    },
    {
      // No known prefill parameter (like Gemini above) -- externalChatLinks
      // still copies the question to the clipboard first, ready to paste
      // once GroqChat opens.
      id: "groq", name: "Groq", homeUrl: "https://chat.groq.com/", buildUrl: null,
    },
  ];

  /* The favorite saved from the AI settings dialog's <ModelPicker> island
   * (see frontend/src/main.tsx) -- `null` if none is set or the stored
   * value isn't one of the ids above. */
  function loadExternalChatFavorite() {
    try {
      var raw = localStorage.getItem("helech-va-ruach:ai-external-chat-favorite");
      return EXTERNAL_CHAT_PROVIDERS.filter(function (p) { return p.id === raw; })[0] || null;
    } catch (err) {
      return null;
    }
  }

  function copyToClipboard(text) {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).catch(function () { /* nothing actionable here */ });
      }
    } catch (err) { /* best effort only */ }
  }

  /* Plain-text version of the same question app/ai.py asks the model --
   * doesn't need to match its engineered prompt verbatim, just give an
   * external chat enough context to work with. Localized to the current UI
   * language (the intro line only -- the Talmud text and citations inside
   * it stay Hebrew/Aramaic regardless, same as everywhere else in this app). */
  function externalQuestionText(groups) {
    var lines = [t(locale, "external.questionIntro"), ""];
    groups.slice(0, 5).forEach(function (group) {
      lines.push("Query: " + group.query);
      group.results.slice(0, 6).forEach(function (result) {
        lines.push("- (" + result.citation + ") " + result.before + " " + result.match + " " + result.after);
      });
      lines.push("");
    });
    return lines.join("\n").trim();
  }

  /* A row of provider links. With `question`, a link that supports a
   * prefill parameter opens pre-filled; every link (prefillable or not)
   * copies the question to the clipboard first, so a provider like Gemini
   * with no known prefill parameter still opens ready to paste into. With
   * `question` omitted (the settings dialog's generic "no key at all"
   * list, not tied to any particular search), every link just opens the
   * plain homepage and nothing is copied. */
  function externalChatLinks(question) {
    var wrap = el("div", "external-links");
    EXTERNAL_CHAT_PROVIDERS.forEach(function (provider) {
      var link = document.createElement("a");
      link.className = "external-link";
      link.textContent = provider.name;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.href = (question && provider.buildUrl) ? provider.buildUrl(question) : provider.homeUrl;
      if (question) {
        link.addEventListener("click", function () {
          copyToClipboard(question);
          toast(t(locale, "external.copiedToast"), 7000);
        });
      }
      wrap.appendChild(link);
    });
    return wrap;
  }

  /* The "find connections" failure state for every code in NEEDS_KEY_CODES
   * (see below) -- one cohesive block rather than a red error box followed
   * by a separately-styled paragraph underneath it, which visitors read as
   * "that's the end of the message" and never got to. `reason` is already
   * the localized per-code message (e.g. "No AI key is available"); if a
   * favorite external app is saved, its own button leads -- pressing it
   * opens that app with the question ready to paste, no key needed -- with
   * the rest of the providers a click away instead of a wall of five links. */
  function noProviderNotice(reason, groups) {
    var box = el("div", "connections-noprovider");
    var favorite = loadExternalChatFavorite();
    var question = externalQuestionText(groups);

    box.appendChild(el("p", "connections-noprovider-reason", reason));
    box.appendChild(el("p", "connections-noprovider-cta", t(locale, "connections.error.tryOwnKey")));

    var actions = el("div", "connections-noprovider-actions");
    actions.appendChild(aiKeysButton());

    if (favorite) {
      var askBtn = el("button", "connections-ask-favorite-btn", t(locale, "connections.noProvider.askFavorite", { favorite: favorite.name }));
      askBtn.type = "button";
      askBtn.addEventListener("click", function () {
        copyToClipboard(question);
        toast(t(locale, "external.copiedToast"), 7000);
        window.open(favorite.buildUrl ? favorite.buildUrl(question) : favorite.homeUrl, "_blank", "noopener,noreferrer");
      });
      actions.appendChild(askBtn);
    }
    box.appendChild(actions);

    if (favorite) {
      var otherToggle = el("button", "connections-settings-link", t(locale, "connections.noProvider.otherProvider"));
      otherToggle.type = "button";
      var otherWrap = el("div", "connections-external-wrap");
      otherWrap.hidden = true;
      otherToggle.addEventListener("click", function () {
        if (otherWrap.hidden) {
          otherWrap.innerHTML = "";
          otherWrap.appendChild(externalChatLinks(question));
          otherWrap.hidden = false;
        } else {
          otherWrap.hidden = true;
        }
      });
      box.appendChild(otherToggle);
      box.appendChild(otherWrap);
    } else {
      box.appendChild(externalChatLinks(question));
    }

    return box;
  }

  // --- AI connections (optional) ------------------------------------------
  //
  // Section itself renders whenever there are at least 2 individual result
  // rows on screen to relate to each other -- true both for a single search
  // term with several occurrences (look for a pattern across them) and for
  // several comma-separated terms (look for what links them), so the gate is
  // on total result count, not on how many groups the query happened to have
  // (see hasEnoughToConnect below). What actually gets sent is opt-in, not
  // automatic: each visible result card has its own checkbox (none checked
  // by default -- see resultCard/createSelection), only cards currently
  // rendered on screen can be checked at all, and the button itself stays
  // disabled until at least 2 are (a single row has nothing to connect to).
  // Posts exactly the checked rows -- selection.groups() -- rather than
  // re-searching or auto-including everything on screen, so what gets
  // analyzed is always what the visitor actually chose. The browser runs it
  // on the visitor's own key (requestAnalysis above). A request that fails
  // surfaces a plain inline error, with a nudge toward AI settings and the
  // external-AI fallback for the failure codes that mean "no usable key
  // here" (see NEEDS_KEY_CODES below).

  // Every way this browser's own AI path can fail: no key configured, or the
  // service of the key did not answer (frontend/src/browserAi.ts tells why). Each
  // gets the way to the keys in the settings and to the external AIs, which always answer.
  var NEEDS_KEY_CODES = ["no_credential", "key_refused", "quota_used", "service_busy", "provider_unreachable", "own_key_failed", "provider_error"];

  function connectionsSection(data, selection, restored) {
    var section = el("section", "connections");

    var hint = el("p", "connections-hint");
    section.appendChild(hint);

    var button = el("button", "connections-btn", t(locale, "connections.button"));
    button.type = "button";
    button.disabled = true;

    var linksRow = el("div", "connections-links");
    var settingsLink = el("button", "connections-settings-link", t(locale, "connections.settingsLink"));
    settingsLink.type = "button";
    settingsLink.addEventListener("click", openAiKeys);
    linksRow.appendChild(settingsLink);

    var externalToggle = el("button", "connections-settings-link", t(locale, "connections.orExternal"));
    externalToggle.type = "button";
    var externalWrap = el("div", "connections-external-wrap");
    externalWrap.hidden = true;
    externalToggle.addEventListener("click", function () {
      if (externalWrap.hidden) {
        externalWrap.innerHTML = "";
        externalWrap.appendChild(externalChatLinks(externalQuestionText(selection.groups())));
        externalWrap.hidden = false;
      } else {
        externalWrap.hidden = true;
      }
    });
    linksRow.appendChild(externalToggle);

    var body = el("div", "connections-body");
    body.hidden = true;

    section.appendChild(button);
    section.appendChild(linksRow);
    section.appendChild(externalWrap);
    section.appendChild(body);

    // Live hint + button enablement, driven by every checkbox toggle across
    // every group's cards (including ones loaded later via "show more") --
    // selection is a single object shared by reference with every
    // resultCard, so this fires regardless of where the toggle happened.
    function updateState() {
      var n = selection.count();
      button.disabled = n < 2;
      if (n === 0) {
        hint.textContent = t(locale, "connections.selectHint");
      } else if (n === 1) {
        hint.textContent = t(locale, "connections.selectHintOneMore");
      } else {
        hint.textContent = plural(locale, "connections.selectedCount", n);
      }
    }
    selection.onChange(updateState);
    updateState();

    // The answer in the body, from a fresh request or a saved one.
    function showAnswer(connection, groups) {
      body.appendChild(el("p", "connections-answer-label", t(locale, "connections.answerLabel")));
      body.appendChild(el("p", "connections-text", connection));
      var chatBtn = el("button", "connections-btn connections-chat-btn", t(locale, "chat.continueButton"));
      chatBtn.type = "button";
      chatBtn.addEventListener("click", function () {
        openAiChat(groups, connection);
      });
      body.appendChild(chatBtn);
      body.hidden = false;
      section.classList.add("answered");
      // Deliberately left visible and re-enabled, not hidden away: the
      // checkboxes on the result cards are still live, so a visitor can
      // change what's selected and press this again for a fresh answer
      // without having to redo the whole search from scratch (this used
      // to hide button/links/hint outright -- once the "still shows
      // מחפש קשר" CSS-specificity bug got fixed and `hidden` actually
      // started working, that read as "the AI panel just disappeared").
      button.disabled = selection.count() < 2;
      button.textContent = t(locale, "connections.button");
    }

    if (restored) showAnswer(restored.text, restored.groups);

    button.addEventListener("click", function () {
      var groups = selection.groups();
      if (groups.length === 0) return; // button is disabled below 2, but be defensive

      button.disabled = true;
      button.textContent = t(locale, "connections.loading");
      body.hidden = true;
      body.innerHTML = "";

      requestAnalysis(groups)
        .then(function (connection) {
          showAnswer(connection, groups);
          // The visitor may have searched again while it was thinking: its answer is for
          // results that are no longer the ones kept.
          if (lastSearchData !== data) return;
          searchAnswer = { text: connection, groups: groups };
        })
        .catch(function (err) {
          var message = analysisErrorMessage(err, "connections.error.generic");
          if (err.code && NEEDS_KEY_CODES.indexOf(err.code) !== -1) {
            body.appendChild(noProviderNotice(message, groups));
          } else {
            body.appendChild(notice(t(locale, "error.title"), message, "error"));
          }
          body.hidden = false;
          button.disabled = selection.count() < 2;
          button.textContent = t(locale, "connections.button");
        });
    });

    return section;
  }

  // --- AI chat: continue the conversation (optional) ----------------------
  //
  // Opened from the "continue chatting" button under a connections-section
  // answer (see connectionsSection above), in a modal <dialog> like the AI
  // settings one. Conversation state lives only in this closure for as long
  // as the dialog is open -- nothing is kept server-side between requests
  // (see app/ai.py's module docstring), so every follow-up resends the full
  // exchange so far as `history` alongside the same `groups` the original
  // answer was about. Reopening the dialog on a fresh "find connections"
  // answer resets it; there's exactly one chat dialog on the page, shared
  // across however many connections-sections a visitor works through.

  var chatDialog = document.getElementById("ai-chat-dialog");
  var chatMessagesEl = document.getElementById("ai-chat-messages");
  var chatInput = document.getElementById("ai-chat-input");
  var chatSendBtn = document.getElementById("ai-chat-send");
  var chatSaveBtn = document.getElementById("ai-chat-save");
  var chatSavedToggle = document.getElementById("ai-chat-saved-toggle");
  var chatSelectBtn = document.getElementById("ai-chat-select");
  var chatActionsEl = document.getElementById("ai-chat-actions");
  var chatPickedEl = document.getElementById("ai-chat-picked");
  var chatSavedEl = document.getElementById("ai-chat-saved");

  var chatGroups = null; // set: a chat about search results; null: a free chat about the open page
  var chatTurns = []; // history sent so far: [{role, content}, ...]
  var chatOpen = false;
  var chatPage = null; // free chat: the page it is about, or null
  var chatSelectionText = ""; // free chat: the passage selected when it was opened
  var chatSavedId = null; // set once the conversation is kept; every later reply updates the kept copy
  var SEARCH_LINE = /^\s*SEARCH:\s*(.+?)\s*$/;

  function chatBubble(role, text) {
    return el("p", "ai-chat-bubble ai-chat-bubble-" + role, text);
  }

  // --- Copy and share parts of the chat -----------------------------------
  // A tap on a message offers copy / share / select more; "בחירה" picks several messages (or all).
  var CHAT_BUBBLES = ".ai-chat-bubble-user, .ai-chat-bubble-assistant";
  var CHAT_SKIPPED = ".ai-chat-intro, .ai-chat-bubble-pending";

  function chatBubbles() {
    return Array.prototype.filter.call(chatMessagesEl.querySelectorAll(CHAT_BUBBLES), function (bubble) {
      return !bubble.matches(CHAT_SKIPPED);
    });
  }

  function bubbleText(bubble) {
    var copy = bubble.cloneNode(true);
    Array.prototype.forEach.call(copy.querySelectorAll(".ai-chat-search"), function (button) { button.remove(); });
    return copy.textContent.trim();
  }

  // One message is copied as it is; several carry who said what.
  function chatPayload(bubbles) {
    if (bubbles.length === 1) return bubbleText(bubbles[0]);
    return bubbles.map(function (bubble) {
      var who = bubble.classList.contains("ai-chat-bubble-user") ? "chat.roleUser" : "chat.roleAi";
      return t(locale, who) + ": " + bubbleText(bubble);
    }).join("\n\n");
  }

  function copyText(text) {
    function legacy() {
      var area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (err) { ok = false; }
      document.body.removeChild(area);
      toast(t(locale, ok ? "copy.toastCopied" : "copy.toastFailed"));
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { toast(t(locale, "copy.toastCopied")); }, legacy);
    } else {
      legacy();
    }
  }

  // The OS share sheet where there is one; otherwise the same copy, so it is never a dead end.
  function shareText(text) {
    if (!navigator.share) {
      copyText(text);
      return;
    }
    navigator.share({ text: text }).catch(function (err) {
      if (err && err.name === "AbortError") return; // the visitor cancelled the share sheet
      copyText(text);
    });
  }

  function closeChatMenu() {
    var menu = chatMessagesEl.querySelector(".chat-menu");
    if (menu) menu.remove();
  }

  function syncChatPicked() {
    // The links were made from the messages picked then; picking differently makes them stale.
    chatExternalWrap.hidden = true;
    var picked = chatMessagesEl.querySelectorAll(".chat-picked").length;
    chatPickedEl.textContent = t(locale, "chat.picked", { n: picked });
    document.getElementById("ai-chat-copy").disabled = !picked;
    document.getElementById("ai-chat-share").disabled = !picked;
  }

  function enterChatSelect(first) {
    closeChatMenu();
    chatMessagesEl.classList.add("chat-selecting");
    chatDialog.classList.add("chat-selecting");
    chatActionsEl.hidden = false;
    if (first) first.classList.add("chat-picked");
    syncChatPicked();
  }

  function exitChatSelect() {
    chatMessagesEl.classList.remove("chat-selecting");
    chatDialog.classList.remove("chat-selecting");
    chatActionsEl.hidden = true;
    Array.prototype.forEach.call(chatMessagesEl.querySelectorAll(".chat-picked"), function (bubble) {
      bubble.classList.remove("chat-picked");
    });
  }

  function openChatMenu(bubble) {
    closeChatMenu();
    var role = bubble.classList.contains("ai-chat-bubble-user") ? "user" : "assistant";
    var menu = el("div", "chat-menu chat-menu-" + role);
    [["chat.copy", function () { copyText(bubbleText(bubble)); closeChatMenu(); }],
      ["chat.share", function () { shareText(bubbleText(bubble)); closeChatMenu(); }],
      ["chat.pickMore", function () { enterChatSelect(bubble); }]].forEach(function (entry) {
      var button = el("button", "copy", t(locale, entry[0]));
      button.type = "button";
      button.addEventListener("click", entry[1]);
      menu.appendChild(button);
    });
    bubble.after(menu);
  }

  chatMessagesEl.addEventListener("click", function (event) {
    var bubble = event.target.closest(CHAT_BUBBLES);
    if (!bubble || bubble.matches(CHAT_SKIPPED) || event.target.closest("button, a")) return;
    if (String(window.getSelection())) return; // the visitor is selecting text, not tapping
    if (chatMessagesEl.classList.contains("chat-selecting")) {
      bubble.classList.toggle("chat-picked");
      syncChatPicked();
    } else if (bubble.nextElementSibling && bubble.nextElementSibling.classList.contains("chat-menu")) {
      closeChatMenu();
    } else {
      openChatMenu(bubble);
    }
  });

  // What goes to an outside AI: the messages picked, or else the whole conversation. No key is used:
  // the favourite app opens with the text copied, or the list of apps shows.
  var chatExternalBtn = document.getElementById("ai-chat-external");
  var chatExternalWrap = document.getElementById("ai-chat-external-wrap");

  chatExternalBtn.addEventListener("click", function () {
    if (chatMessagesEl.hidden || !chatBubbles().length) {
      toast(t(locale, "chat.externalEmpty"));
      return;
    }
    var picked = chatBubbles().filter(function (bubble) { return bubble.classList.contains("chat-picked"); });
    var text = chatPayload(picked.length ? picked : chatBubbles());
    var favorite = loadExternalChatFavorite();
    if (favorite) {
      copyToClipboard(text);
      toast(t(locale, "external.copiedToast"), 7000);
      window.open(favorite.buildUrl ? favorite.buildUrl(text) : favorite.homeUrl, "_blank", "noopener,noreferrer");
      return;
    }
    chatExternalWrap.innerHTML = "";
    chatExternalWrap.appendChild(externalChatLinks(text));
    chatExternalWrap.hidden = !chatExternalWrap.hidden;
  });

  chatSelectBtn.addEventListener("click", function () {
    if (chatMessagesEl.hidden || !chatBubbles().length) return;
    enterChatSelect(null);
  });
  document.getElementById("ai-chat-select-done").addEventListener("click", exitChatSelect);
  document.getElementById("ai-chat-pick-all").addEventListener("click", function () {
    var bubbles = chatBubbles();
    var every = bubbles.every(function (bubble) { return bubble.classList.contains("chat-picked"); });
    bubbles.forEach(function (bubble) { bubble.classList.toggle("chat-picked", !every); });
    syncChatPicked();
  });
  document.getElementById("ai-chat-copy").addEventListener("click", function () {
    copyText(chatPayload(chatBubbles().filter(function (bubble) { return bubble.classList.contains("chat-picked"); })));
  });
  document.getElementById("ai-chat-share").addEventListener("click", function () {
    shareText(chatPayload(chatBubbles().filter(function (bubble) { return bubble.classList.contains("chat-picked"); })));
  });

  // An answer's "SEARCH: term" lines become buttons that run that search; the rest stays text.
  function assistantBubble(text) {
    var terms = [];
    var prose = text.split("\n").filter(function (line) {
      var found = SEARCH_LINE.exec(line);
      if (found) terms.push(found[1]);
      return !found;
    }).join("\n").trim();
    if (!terms.length) return chatBubble("assistant", text);
    var bubble = el("div", "ai-chat-bubble ai-chat-bubble-assistant");
    if (prose) bubble.appendChild(el("p", "ai-chat-prose", prose));
    terms.forEach(function (term) {
      var button = el("button", "ai-chat-search", t(locale, "chat.searchFor", { term: term }));
      button.type = "button";
      button.addEventListener("click", function () {
        chatDialog.close();
        runSearch(term, true);
      });
      bubble.appendChild(button);
    });
    return bubble;
  }

  function scrollChatToEnd() {
    chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
  }

  function openAiChat(groups, firstAnswer) {
    chatGroups = groups;
    chatSavedId = null;
    chatTurns = [{ role: "assistant", content: firstAnswer }];
    chatMessagesEl.innerHTML = "";
    chatMessagesEl.appendChild(assistantBubble(firstAnswer));
    chatInput.value = "";
    autosizeTextarea(chatInput);
    showChatDialog();
  }

  // The page open in the reader (its text, capped to what the server accepts), or null elsewhere.
  function chatPageContext() {
    var readerOpen = !document.getElementById("reader").hidden;
    if (!readerOpen || !readerData) return null;
    var text = (readerData.sections || []).map(function (section) { return section.text; }).join("\n");
    return { citation: readerData.citation, text: text.slice(0, 19000) };
  }

  // A tap on the AI button clears a selection on a phone before the click arrives, so the last selection
  // is remembered for a few seconds, and used once.
  var SELECTION_MEMORY_MS = 15000;
  var lastSelection = { text: "", at: 0 };

  document.addEventListener("selectionchange", function () {
    var text = window.getSelection ? window.getSelection().toString().trim() : "";
    if (text) lastSelection = { text: text, at: Date.now() };
  });

  function chatSelection() {
    var current = window.getSelection ? window.getSelection().toString().trim() : "";
    var recent = Date.now() - lastSelection.at < SELECTION_MEMORY_MS ? lastSelection.text : "";
    lastSelection = { text: "", at: 0 };
    return (current || recent).slice(0, 3900);
  }

  // The passage the question is about, at the top of the window, with a way to drop it from the question.
  function chatQuoteCard() {
    if (!chatSelectionText) return null;
    var card = el("div", "ai-chat-quote");
    card.appendChild(el("p", "ai-chat-quote-head", t(locale, "chat.quoteHeading")));
    var body = el("p", "ai-chat-quote-text", chatSelectionText);
    body.dir = "auto";
    card.appendChild(body);
    var actions = el("div", "ai-chat-quote-actions");
    if (chatSelectionText.length > 140) {
      var more = el("button", "copy", t(locale, "chat.quoteMore"));
      more.type = "button";
      more.addEventListener("click", function () {
        var open = card.classList.toggle("ai-chat-quote-open");
        more.textContent = t(locale, open ? "chat.quoteLess" : "chat.quoteMore");
      });
      actions.appendChild(more);
    }
    var drop = el("button", "copy", t(locale, "chat.quoteRemove"));
    drop.type = "button";
    drop.addEventListener("click", function () {
      chatSelectionText = "";
      card.remove();
    });
    actions.appendChild(drop);
    card.appendChild(actions);
    return card;
  }

  function showChatQuote() {
    var card = chatQuoteCard();
    if (card) chatMessagesEl.insertBefore(card, chatMessagesEl.firstChild);
  }

  // A free chat: asked at any time, about the open page and the selected passage if there are any.
  // `passage` is given when the question is about one paragraph; otherwise it is the selection, if any.
  function openFreeChat(passage) {
    chatGroups = null;
    chatSavedId = null;
    chatTurns = [];
    chatPage = chatPageContext();
    chatSelectionText = typeof passage === "string" ? passage.slice(0, 3900) : chatSelection();
    chatMessagesEl.innerHTML = "";
    showChatQuote();
    var intro = chatPage
      ? t(locale, "chat.introPage", { citation: chatPage.citation })
      : t(locale, "chat.intro");
    // The passage card already says what the question is about, so the greeting is left out.
    if (!chatSelectionText) {
      var greeting = chatBubble("assistant", intro);
      greeting.classList.add("ai-chat-intro");
      chatMessagesEl.appendChild(greeting);
    }
    if (!savedKeyCount()) chatMessagesEl.appendChild(chatNoKeyNote());
    chatInput.value = "";
    autosizeTextarea(chatInput);
    showChatDialog();
  }

  function showChatDialog(untouched) {
    exitChatSelect();
    chatExternalWrap.hidden = true;
    chatOpen = true;
    chatInput.placeholder = t(locale, chatSelectionText ? "chat.placeholderPassage" : "chat.placeholder");
    chatSavedEl.hidden = true;
    chatMessagesEl.hidden = false;
    syncChatSaveButton();
    syncChatSavedCount();
    if (typeof chatDialog.showModal === "function") {
      chatDialog.showModal();
    } else {
      chatDialog.setAttribute("open", "");
    }
    scrollChatToEnd();
    if (!untouched) chatInput.focus(); // a phone opens its keyboard for it
  }

  // The event comes late, when the window may be open again.
  chatDialog.addEventListener("close", function () { chatOpen = chatDialog.open; });

  // Said before the first question, and not only once it failed.
  function chatNoKeyNote() {
    var note = el("div", "ai-chat-nokey");
    note.appendChild(el("p", null, t(locale, "chat.noKey")));
    note.appendChild(aiKeysButton());
    note.appendChild(el("p", null, t(locale, "chat.withoutKey")));
    return note;
  }

  // The settings open over the chat; back in it with a key, the note about having none is gone.
  aiDialog.addEventListener("close", function () {
    var note = chatMessagesEl.querySelector(".ai-chat-nokey");
    if (note && savedKeyCount()) note.remove();
  });

  // --- Keeping a conversation ----------------------------------------------

  function chatTitle() {
    var first = chatTurns.filter(function (turn) { return turn.role === "user"; })[0];
    var text = first ? first.content : chatPage ? chatPage.citation : chatTurns.length ? chatTurns[0].content : "";
    text = text.replace(/\s+/g, " ").trim();
    return text.length > 70 ? text.slice(0, 70) + "…" : text || t(locale, "chat.heading");
  }

  function keepChat() {
    if (!chatSavedId) chatSavedId = "chat|" + Date.now();
    return savedPut({
      id: chatSavedId, kind: "chat", kept: true, savedAt: Date.now(), title: chatTitle(),
      data: { turns: chatTurns, groups: chatGroups, page: chatPage, selection: chatSelectionText },
    });
  }

  // Once kept, the button only says so (a second tap must not delete the chat); a kept chat is removed
  // from the saved list.
  function syncChatSaveButton() {
    var kept = Boolean(chatSavedId);
    chatSaveBtn.setAttribute("aria-pressed", kept ? "true" : "false");
    chatSaveBtn.textContent = t(locale, kept ? "chat.saved" : "chat.save");
    chatSaveBtn.disabled = kept || !chatTurns.length;
  }

  // "Saved chats (3)": how many are kept, so a saved chat is seen to have been added.
  function syncChatSavedCount() {
    savedAll().then(function (items) {
      var count = items.filter(function (item) { return item.kind === "chat" && item.kept; }).length;
      chatSavedToggle.textContent = t(locale, "chat.savedList") + (count ? " (" + count + ")" : "");
    }).catch(function () {});
  }

  chatSaveBtn.addEventListener("click", function () {
    if (chatSavedId) return;
    keepChat().then(function () {
      syncChatSaveButton();
      syncChatSavedCount();
      toast(t(locale, "chat.savedToast"), 3500);
    }).catch(function () {
      chatSaveBtn.textContent = "!"; // not kept: the browser refused the write
    });
  });

  function restoreChat(item) {
    exitChatSelect();
    chatExternalWrap.hidden = true;
    var data = item.data;
    chatSavedId = item.id;
    chatTurns = data.turns;
    chatGroups = data.groups;
    chatPage = data.page;
    chatSelectionText = data.selection;
    chatMessagesEl.innerHTML = "";
    showChatQuote();
    chatTurns.forEach(function (turn) {
      chatMessagesEl.appendChild(turn.role === "user" ? chatBubble("user", turn.content) : assistantBubble(turn.content));
    });
    chatSavedEl.hidden = true;
    chatMessagesEl.hidden = false;
    syncChatSaveButton();
    scrollChatToEnd();
  }

  // One saved chat as a row of its own: the first question, then its date and length. The chat open
  // now is marked, and a delete needs a second tap.
  function savedChatRow(item) {
    var row = el("div", "reader-saved-row chat-saved-row");
    row.classList.toggle("chat-saved-current", item.id === chatSavedId);
    var opener = el("button", "reader-saved-open chat-saved-open");
    opener.type = "button";
    opener.appendChild(el("span", "chat-saved-title", item.title));
    var meta = [];
    if (item.id === chatSavedId) meta.push(t(locale, "chat.current"));
    if (item.savedAt) meta.push(new Date(item.savedAt).toLocaleDateString(locale, { day: "numeric", month: "short", year: "numeric" }));
    meta.push(t(locale, "chat.messageCount", { n: item.data.turns.length }));
    opener.appendChild(el("span", "chat-saved-meta", meta.join(" · ")));
    opener.addEventListener("click", function () { restoreChat(item); });
    var remove = el("button", "reader-saved-remove chat-saved-remove", "✕");
    remove.type = "button";
    remove.setAttribute("aria-label", t(locale, "reader.delete"));
    remove.addEventListener("click", function () {
      if (!remove.classList.contains("chat-saved-sure")) {
        remove.classList.add("chat-saved-sure");
        remove.textContent = t(locale, "chat.deleteSure");
        setTimeout(function () {
          remove.classList.remove("chat-saved-sure");
          remove.textContent = "✕";
        }, 4000);
        return;
      }
      savedDelete(item.id).then(function () {
        if (chatSavedId === item.id) { chatSavedId = null; syncChatSaveButton(); }
        renderSavedChats();
        syncChatSavedCount();
      }).catch(function () { remove.textContent = "!"; });
    });
    row.appendChild(opener);
    row.appendChild(remove);
    return row;
  }

  // The newest rows show, as many as the "rows to show" setting says; the rest wait behind a button.
  function renderSavedChats() {
    savedAll().then(function (items) {
      var chats = items.filter(function (item) { return item.kind === "chat" && item.kept; });
      chats.sort(function (a, b) { return b.savedAt - a.savedAt; });
      chatSavedEl.textContent = "";
      chatSavedEl.appendChild(el("p", "reader-saved-heading", t(locale, chats.length ? "chat.savedCount" : "chat.savedEmpty", { n: chats.length })));
      appendLimited(chatSavedEl, chats.map(savedChatRow), "chats", renderSavedChats);
    }).catch(function () {});
  }

  chatSavedToggle.addEventListener("click", function () {
    chatSavedEl.hidden = !chatSavedEl.hidden;
    chatMessagesEl.hidden = !chatSavedEl.hidden;
    if (!chatSavedEl.hidden) renderSavedChats();
  });

  function sendChatMessage() {
    var question = chatInput.value.trim();
    if (!question || !chatOpen || chatSendBtn.disabled) return;

    var userBubble = chatBubble("user", question);
    chatMessagesEl.appendChild(userBubble);
    chatInput.value = "";
    autosizeTextarea(chatInput);
    chatSendBtn.disabled = true;

    var pending = chatBubble("assistant", t(locale, "chat.thinking"));
    pending.classList.add("ai-chat-bubble-pending");
    chatMessagesEl.appendChild(pending);
    scrollChatToEnd();

    // Sent, not yet committed to chatTurns -- only on a successful reply,
    // so a failed question can be retried without duplicating it in history.
    var turnsForRequest = chatTurns.concat([{ role: "user", content: question }]);

    var answered = chatGroups
      ? requestAnalysis(chatGroups, turnsForRequest)
      : requestChat(chatPage, chatSelectionText, turnsForRequest);
    answered
      .then(function (connection) {
        pending.remove();
        chatMessagesEl.appendChild(assistantBubble(connection));
        chatTurns = turnsForRequest.concat([{ role: "assistant", content: connection }]);
        if (chatSavedId) keepChat().catch(function () {});
        syncChatSaveButton();
      })
      .catch(function (err) {
        pending.remove();
        var errorBubble = el("div", "ai-chat-bubble ai-chat-bubble-error");
        errorBubble.appendChild(document.createTextNode(analysisErrorMessage(err, "chat.error.generic")));
        // Where the cause is not one we know, the service's own reason is what tells the visitor what to fix;
        // it never contains the key.
        if ((err.code === "own_key_failed" || err.code === "provider_error") && err.message !== err.code) {
          var detail = el("p", "ai-chat-detail", err.message);
          detail.dir = "ltr";
          errorBubble.appendChild(detail);
        }
        var actions = el("div", "ai-chat-error-actions");
        if (NEEDS_KEY_CODES.indexOf(err.code) !== -1) actions.appendChild(aiKeysButton());
        var retry = el("button", "copy ai-chat-retry", t(locale, "chat.retry"));
        retry.type = "button";
        retry.addEventListener("click", function () {
          errorBubble.remove();
          userBubble.remove();
          chatInput.value = question;
          sendChatMessage();
        });
        actions.appendChild(retry);
        errorBubble.appendChild(actions);
        if (err.code === "no_credential") {
          var note = chatMessagesEl.querySelector(".ai-chat-nokey"); // the same, said again here
          if (note) note.remove();
        }
        if (NEEDS_KEY_CODES.indexOf(err.code) !== -1 && err.code !== "provider_unreachable") {
          errorBubble.appendChild(el("p", "ai-chat-withoutkey", t(locale, "chat.withoutKeySent")));
        }
        chatMessagesEl.appendChild(errorBubble);
      })
      .then(function () {
        chatSendBtn.disabled = false;
        scrollChatToEnd();
      });
  }

  chatInput.addEventListener("input", function () {
    autosizeTextarea(chatInput);
  });
  // Enter sends (textareas don't submit their form on Enter on their own,
  // same reasoning as #q's own keydown handler above); Shift+Enter still
  // inserts a newline for a multi-line follow-up.
  chatInput.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendChatMessage();
    }
  });
  chatSendBtn.addEventListener("click", sendChatMessage);
  document.getElementById("chat-btn").addEventListener("click", function () { openFreeChat(); });

  function hasEnoughToConnect(data) {
    var total = 0;
    for (var i = 0; i < data.groups.length; i++) {
      total += data.groups[i].total;
      if (total >= 2) return true;
    }
    return false;
  }

  // The search's first term, carried to another study app in a new tab so this page and its
  // results stay where they are. Each target's own address (config.js) takes a #q= or #t= link
  // that runs the search on arrival.
  function crossAppLinks(query, targets) {
    var term = (query || "").split(/[,،;]/)[0].trim();
    var row = el("p", "cross-app-row");
    if (!term) return row;
    row.appendChild(el("span", "cross-app-label", t(locale, "cross.label")));
    targets.forEach(function (target) {
      var link = el("a", "copy cross-app", t(locale, target.label));
      link.href = target.base + target.hash + encodeURIComponent(term);
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      row.appendChild(link);
    });
    return row;
  }

  function searchLinks(query) {
    return crossAppLinks(query, [
      { base: window.SHAS_RADAR_BASE, hash: "/#q=", label: "cross.gemara" },
      { base: window.OT_VA_OT_BASE, hash: "/#t=", label: "cross.tanakh" },
    ]);
  }

  function render(data, snapshot) {
    results.innerHTML = "";
    if (searchLang() === "he" && data.groups.length) {
      results.appendChild(el("p", "tap-hint", t(locale, "results.tapWordHint")));
    }
    // One selection, shared by reference between the connections section
    // and every card in every group (including cards from a later "show
    // more" page) -- a single source of truth for what's currently checked.
    var selection = createSelection();
    // Above the results, not below: it's the first thing offered on a
    // search worth analyzing, not an afterthought scrolled past.
    if (hasEnoughToConnect(data)) {
      results.appendChild(connectionsSection(data, selection, searchAnswer));
    }
    data.groups.forEach(function (group) {
      results.appendChild(renderGroup(group, snapshot, selection));
    });
  }

  function renderSkeleton() {
    results.innerHTML = "";
    for (var i = 0; i < 3; i++) {
      var card = el("article", "card skeleton");
      for (var j = 0; j < 4; j++) card.appendChild(el("div", "line"));
      results.appendChild(card);
    }
  }

  // --- Language switching ------------------------------------------------

  // The author's other apps, listed in settings; this one is left out. Fixed addresses, never taken from a link.
  var OTHER_APPS = [{"id": "shasRadar", "url": "https://shas-radar.vercel.app"}, {"id": "otVaOt", "url": "https://ot-va-ot.vercel.app"}, {"id": "helechVaRuach", "url": "https://helech-va-ruach.vercel.app"}, {"id": "kachMispar", "url": "https://kach-mispar.vercel.app/"}, {"id": "azKavanu", "url": "https://kavanu-yahad.vercel.app"}, {"id": "hub", "url": "https://joka-7-apps.vercel.app"}];

  function renderOtherApps() {
    var list = document.getElementById("settings-apps");
    list.textContent = "";
    OTHER_APPS.forEach(function (app) {
      if (app.id === "helechVaRuach") return;
      var item = document.createElement("li");
      var link = document.createElement("a");
      link.href = app.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.appendChild(el("span", "settings-app-name", t(locale, "apps." + app.id + ".name")));
      link.appendChild(el("span", "settings-app-desc", t(locale, "apps." + app.id + ".desc")));
      item.appendChild(link);
      list.appendChild(item);
    });
  }

  function applyStaticTranslations() {
    renderOtherApps();
    document.documentElement.lang = locale;
    document.documentElement.dir = DIR[locale];
    document.title = t(locale, "doc.title");
    document.getElementById("meta-description").setAttribute("content", t(locale, "meta.description"));

    var nodes = document.querySelectorAll("[data-i18n]");
    for (var i = 0; i < nodes.length; i++) {
      nodes[i].textContent = t(locale, nodes[i].getAttribute("data-i18n"));
    }
    var ariaNodes = document.querySelectorAll("[data-i18n-aria-label]");
    for (var j = 0; j < ariaNodes.length; j++) {
      ariaNodes[j].setAttribute("aria-label", t(locale, ariaNodes[j].getAttribute("data-i18n-aria-label")));
    }

    var placeholderNodes = document.querySelectorAll("[data-i18n-placeholder]");
    for (var k = 0; k < placeholderNodes.length; k++) {
      placeholderNodes[k].setAttribute("placeholder", t(locale, placeholderNodes[k].getAttribute("data-i18n-placeholder")));
    }

    labelNiqqudKeys();

    syncSearchLang();
    syncReaderSearch();

    renderFooterAttribution();

    if (lastBooks) populateBookSelect();
    if (lastUnits) populateUnitSelect(lastUnits);
    if (dailyCycles) {
      populateDailyCycles();
      if (dailyPosition) dailyCycleSelect.value = dailyPosition.cycle;
    }
    if (dailyPosition) {
      syncLearnedButton();
      refreshCalendar();
    }
    if (readerBooks) populateReaderBooks();
    if (readerPosition) {
      readerBookSelect.value = readerPosition.book;
      syncBookButton();
      if (readerData) renderReaderPage(readerData);
    }
    if (bookmarks) bookmarks.refresh();

    // Tells the mounted <ModelPicker> island to relabel itself -- it has no
    // other way to learn about a locale switch (see frontend/src/main.tsx).
    window.dispatchEvent(new CustomEvent(LOCALE_CHANGED_EVENT, { detail: locale }));
    if (installHelpDialog.open) openInstallHelp();
    if (installOffer) installOffer.refresh();

    var buttons = langSwitch.querySelectorAll(".lang-btn");
    for (var k = 0; k < buttons.length; k++) {
      var isActive = buttons[k].dataset.lang === locale;
      buttons[k].classList.toggle("active", isActive);
      buttons[k].setAttribute("aria-pressed", isActive ? "true" : "false");
    }
    if (drive) renderDrive(drive.state());
  }


  function setLocale(next) {
    if (!I18N.isSupported(next) || next === locale) return;
    locale = next;
    saveLocale(locale);
    forgetTextLang();
    forgetSearchLang();
    applyStaticTranslations();
    syncSaveUI();
    // Redraw the current results in the new language without a network
    // round-trip -- the data itself doesn't change, only its labels. Any
    // "show more" pages loaded before the switch reset to the first page,
    // the same simplification פסוק לשם makes for its own "show more".
    if (lastSearchData) render(lastSearchData, lastSnapshot);
    renderSavedList();
  }

  langSwitch.addEventListener("click", function (event) {
    var button = event.target.closest(".lang-btn");
    if (button) setLocale(button.dataset.lang);
  });

  // The colour theme (static/theme.js): the device's own by default, or light, or dark.
  var themeSwitch = document.getElementById("theme-switch");

  function syncThemeButtons() {
    var chosen = window.ThemeChoice.get();
    Array.prototype.forEach.call(themeSwitch.querySelectorAll(".lang-btn"), function (button) {
      var isActive = button.dataset.theme === chosen;
      button.classList.toggle("active", isActive);
      button.setAttribute("aria-pressed", isActive ? "true" : "false");
    });
  }

  themeSwitch.addEventListener("click", function (event) {
    var button = event.target.closest(".lang-btn");
    if (!button) return;
    window.ThemeChoice.set(button.dataset.theme);
    syncThemeButtons();
  });
  syncThemeButtons();

  // The reading text's size: small, normal (none stored) or large. Only the study text and the
  // commentaries follow it (styles.css, --read-scale).
  var TEXT_SIZE_KEY = "helech-va-ruach:text-size";
  var textSizeSwitch = document.getElementById("text-size-switch");

  function storedTextSize() {
    try {
      var value = localStorage.getItem(TEXT_SIZE_KEY);
      return value === "small" || value === "large" ? value : "";
    } catch (err) {
      return "";
    }
  }

  function applyTextSize(size) {
    if (size) document.documentElement.setAttribute("data-text-size", size);
    else document.documentElement.removeAttribute("data-text-size");
    Array.prototype.forEach.call(textSizeSwitch.querySelectorAll(".lang-btn"), function (button) {
      var isActive = button.dataset.size === size;
      button.classList.toggle("active", isActive);
      button.setAttribute("aria-pressed", isActive ? "true" : "false");
    });
  }

  textSizeSwitch.addEventListener("click", function (event) {
    var button = event.target.closest(".lang-btn");
    if (!button) return;
    try {
      if (button.dataset.size) localStorage.setItem(TEXT_SIZE_KEY, button.dataset.size);
      else localStorage.removeItem(TEXT_SIZE_KEY);
    } catch (err) { /* not kept, still shown */ }
    applyTextSize(button.dataset.size);
  });
  applyTextSize(storedTextSize());

  // --- Install (Add to Home Screen) ---------------------------------------
  // The rows and the bar are static/install-offer.js; here are the steps by hand, and what differs in this app.

  var installOffer = null;
  var installHelpDialog = document.getElementById("install-help-dialog");
  var installHelpSteps = document.getElementById("install-help-steps");

  function isStandalone() {
    return window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone === true;
  }

  function isIOS() {
    return /iphone|ipad|ipod/i.test(navigator.userAgent) && !window.MSStream;
  }

  // --- Feedback ---------------------------------------------------------------
  // The form files an issue through the server (POST /api/feedback), so a visitor needs no GitHub
  // account. Without script the footer link still goes to GitHub's own new-issue page.
  var feedbackDialog = document.getElementById("feedback-dialog");
  var feedbackForm = document.getElementById("feedback-form");
  var feedbackStatus = document.getElementById("feedback-status");
  var feedbackSend = document.getElementById("feedback-send");
  var FEEDBACK_ERRORS = { 429: "feedback.rateLimited", 501: "feedback.unavailable" };

  // Opened from the settings footer link and from the button at the bottom of the page.
  ["feedback-link", "footer-feedback"].forEach(function (id) {
    document.getElementById(id).addEventListener("click", function (event) {
      event.preventDefault();
      feedbackStatus.textContent = "";
      if (typeof feedbackDialog.showModal === "function") feedbackDialog.showModal();
      else feedbackDialog.setAttribute("open", "");
    });
  });
  document.getElementById("feedback-close").addEventListener("click", function () {
    if (typeof feedbackDialog.close === "function") feedbackDialog.close();
    else feedbackDialog.removeAttribute("open");
  });

  feedbackForm.addEventListener("submit", function (event) {
    event.preventDefault();
    var message = document.getElementById("feedback-message").value.trim();
    if (message.length < 5) {
      feedbackStatus.textContent = t(locale, "feedback.tooShort");
      return;
    }
    var contact = document.getElementById("feedback-contact").value.trim();
    if (contact && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(contact)) {
      feedbackStatus.textContent = t(locale, "feedback.badContact");
      return;
    }
    feedbackSend.disabled = true;
    feedbackStatus.textContent = t(locale, "feedback.sending");
    apiFetch("/api/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        kind: document.getElementById("feedback-kind").value,
        message: message,
        contact: contact,
        website: document.getElementById("feedback-website").value,
      }),
    })
      .then(function (response) {
        if (!response.ok) {
          feedbackStatus.textContent = t(locale, FEEDBACK_ERRORS[response.status] || "feedback.failed");
          return;
        }
        feedbackForm.reset();
        feedbackStatus.textContent = t(locale, "feedback.thanks");
      })
      .catch(function () { feedbackStatus.textContent = t(locale, "feedback.failed"); })
      .then(function () { feedbackSend.disabled = false; });
  });

  function openInstallHelp() {
    var step1 = t(locale, isIOS() ? "install.iosStep1" : "install.genericStep1");
    var step2 = t(locale, isIOS() ? "install.iosStep2" : "install.genericStep2");
    installHelpSteps.innerHTML = "";
    installHelpSteps.appendChild(el("li", null, step1));
    installHelpSteps.appendChild(el("li", null, step2));
    if (typeof installHelpDialog.showModal === "function") {
      installHelpDialog.showModal();
    } else {
      installHelpDialog.setAttribute("open", "");
    }
  }

  installOffer = window.InstallOffer.create({
    storage: function () { return localStorage; },
    key: "helech-va-ruach:install-offer",
    // The installed app and the browser share this storage on Android. The packaged app sets it too.
    installedKey: "helech-va-ruach:installed",
    inside: isStandalone() || !!window.DEVICE_ANSWER,
    howKey: isIOS() ? "install.howIos" : "install.how",
    help: openInstallHelp,
    apps: document.getElementById("settings-apps"),
    text: function (key) { return t(locale, key); },
  });

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/sw.js").catch(function () { /* installability just degrades gracefully */ });
    });
  }

  // --- Searching -------------------------------------------------------------

  /*
   * Back to a blank page, and to the bare URL.
   *
   * A search puts its query in the hash so results can be shared and the back
   * button steps between them -- which also means the URL stays "dirty" after
   * one, and reloading or bookmarking re-runs the old search. Clearing drops
   * the hash with replaceState rather than pushState, so it tidies the address
   * bar without adding a history entry of its own (pressing Back still returns
   * to the previous search rather than to an empty page you just left).
   */
  // A phone's keyboard comes up whenever a field is focused, so a field is focused for the visitor only
  // where they have a pointer to type with.
  function focusWhereTypingIsLikely(field) {
    if (window.matchMedia && window.matchMedia("(pointer: coarse)").matches) return;
    field.focus();
  }

  function clearSearch() {
    if (inFlight) {
      inFlight.abort();
      inFlight = null;
    }
    input.value = "";
    autosizeInput();
    lastSearchData = null;
    lastSnapshot = null;
    lastSearchQuery = "";
    syncSearchSaveButton();
    searchAnswer = null;
    results.innerHTML = "";
    results.setAttribute("aria-busy", "false");
    submit.disabled = false;
    history.replaceState(null, "", location.pathname + location.search);
    syncClearButton();
    focusWhereTypingIsLikely(input);
  }

  // Only offered when there is something to clear, so it never sits there as
  // dead weight on a first visit.
  function syncClearButton() {
    clearBtn.hidden = !input.value && !results.firstChild;
  }

  // --- Niqqud keys -----------------------------------------------------------
  //
  // Most keyboards have no easy way to type vowels, so a row of keys inserts one at
  // the caret, after the letter just typed. A word typed with niqqud finds only that
  // vocalization. The server puts the marks on a letter in one order, so a dagesh
  // typed before or after a vowel finds the same words.

  // [text to insert, key suffix of its `niqqud.name.*` label in i18n.js, true if it is a letter with its mark]
  var NIQQUD_KEYS = [
    ["\u05B0", "B0"], ["\u05B1", "B1"], ["\u05B2", "B2"], ["\u05B3", "B3"],
    ["\u05B4", "B4"], ["\u05B5", "B5"], ["\u05B6", "B6"], ["\u05B7", "B7"],
    ["\u05B8", "B8"], ["\u05B9", "B9"], ["\u05BB", "BB"], ["\u05BC", "BC"],
    ["\u05C1", "C1"], ["\u05C2", "C2"],
    // A vav with its mark: the shuruk and the full holam are no mark of their own.
    ["\u05D5\u05BC", "SH", true], ["\u05D5\u05B9", "HM", true],
  ];
  var DOTTED_CIRCLE = "\u25CC";
  var niqqudToggle = document.getElementById("niqqud-toggle");
  var niqqudPad = document.getElementById("niqqud-pad");
  var niqqudNames = [];

  NIQQUD_KEYS.forEach(function (key) {
    var button = el("button", "niqqud-key");
    button.type = "button";
    button.dataset.mark = key[0];
    button.appendChild(el("span", "niqqud-glyph", key[2] ? key[0] : DOTTED_CIRCLE + key[0]));
    var name = el("span", "niqqud-name");
    button.appendChild(name);
    niqqudNames.push([button, name, key[1]]);
    niqqudPad.appendChild(button);
  });

  // The mark's name is shown under it, so a key is never only a shape to guess.
  function labelNiqqudKeys() {
    niqqudNames.forEach(function (entry) {
      var label = t(locale, "niqqud.name." + entry[2]);
      entry[1].textContent = label;
      entry[0].title = label;
      entry[0].setAttribute("aria-label", label);
    });
  }

  function setNiqqudPadOpen(open) {
    niqqudPad.hidden = !open;
    niqqudToggle.setAttribute("aria-expanded", open ? "true" : "false");
  }

  function insertAtCaret(text) {
    var start = input.selectionStart == null ? input.value.length : input.selectionStart;
    var end = input.selectionEnd == null ? start : input.selectionEnd;
    input.value = input.value.slice(0, start) + text + input.value.slice(end);
    input.setSelectionRange(start + text.length, start + text.length);
    input.focus();
    autosizeTextarea(input);
    syncClearButton();
  }

  niqqudToggle.addEventListener("click", function () {
    setNiqqudPadOpen(niqqudPad.hidden);
  });

  // Pressing a key must not take focus from the box, or the caret (and on a
  // phone the keyboard) would be lost with every vowel.
  niqqudPad.addEventListener("mousedown", function (event) {
    event.preventDefault();
  });

  niqqudPad.addEventListener("click", function (event) {
    var key = event.target.closest(".niqqud-key");
    if (key) insertAtCaret(key.dataset.mark);
  });

  // #q (and the AI chat's own composer, see openAiChat below) are
  // <textarea>s styled to look like a single-line field so long text (multi-
  // word chips, pasted phrases, a follow-up question) wraps into view
  // instead of being clipped the way a native <input> would. Growing it
  // back to a fixed height on every change keeps it from ballooning as
  // text is removed; the CSS max-height caps it and hands off to scrolling.
  function autosizeTextarea(node) {
    node.style.height = "auto";
    node.style.height = node.scrollHeight + "px";
  }
  function autosizeInput() {
    autosizeTextarea(input);
  }

  // Outside Hebrew, a search can look in a book's English translation instead of the Hebrew text
  // (`lang=en` on /api/search), for a book that has one. Hebrew | English is chosen above the
  // unit filter.
  function searchLangAvailable() {
    var book = bookById(selectedBook || bookDefault);
    return locale !== "he" && !!(book && book.hasEnglish);
  }

  function searchLang() {
    if (!searchLangAvailable()) return "he";
    try {
      var stored = localStorage.getItem(SEARCH_LANG_KEY);
      if (stored === "he" || stored === "en") return stored;
    } catch (err) { /* storage blocked: the default stands */ }
    return "en";
  }

  function forgetSearchLang() {
    try {
      localStorage.removeItem(SEARCH_LANG_KEY);
    } catch (err) { /* nothing to forget */ }
  }

  function setSearchLang(lang) {
    try { localStorage.setItem(SEARCH_LANG_KEY, lang); } catch (err) { /* not remembered */ }
    syncSearchLang();
  }

  // Words in Hebrew letters are searched in the Hebrew, and words in Latin letters in the English,
  // whichever was chosen: the other search can only refuse them.
  function matchSearchLang(query) {
    if (!searchLangAvailable()) return;
    var hebrew = /[\u05d0-\u05ea]/.test(query);
    var latin = /[a-z]/i.test(query);
    if (hebrew === latin) return; // both, or neither: the visitor's choice stands
    var lang = hebrew ? "he" : "en";
    if (searchLang() !== lang) setSearchLang(lang);
  }

  function syncSearchLang() {
    searchLangField.hidden = !searchLangAvailable();
    var lang = searchLang();
    searchLangSwitch.textContent = "";
    if (searchLangAvailable()) {
      var group = el("div", "text-lang-switch");
      group.setAttribute("role", "group");
      group.setAttribute("aria-label", t(locale, "searchLang.label"));
      [["he", "עברית"], ["en", "English"]].forEach(function (option) {
        var button = el("button", "text-lang-btn", option[1]);
        button.type = "button";
        button.classList.toggle("active", lang === option[0]);
        button.setAttribute("aria-pressed", lang === option[0] ? "true" : "false");
        button.addEventListener("click", function () {
          if (searchLang() !== option[0]) setSearchLang(option[0]);
        });
        group.appendChild(button);
      });
      searchLangSwitch.appendChild(group);
    }
    var english = lang === "en";
    input.setAttribute("dir", english ? "ltr" : "rtl");
    input.placeholder = english
      ? t(locale, "search.placeholderEn")
      : t(locale, "search.placeholder", { example: I18N.PLACEHOLDER_EXAMPLE });
    niqqudBox.hidden = english;
    examplesBox.hidden = english;
  }

  // Tapping a word of a result searches for that word, with its niqqud (the same as in the Tanakh
  // app). The result's DOM is left as the server built it (spans around the match), so the tapped
  // point is mapped back to an offset in the paragraph's plain text.

  // Letters and niqqud. Maqaf, paseq and sof pasuq are left out, so they end a word.
  var WORD_CHAR = /[\u05D0-\u05EA\u0591-\u05BD\u05BF\u05C1\u05C2\u05C4\u05C5\u05C7]/;
  // Cantillation: shown in the text, not typed into the search box.
  var CANTILLATION = /[\u0591-\u05AF\u05BD\u05C0\u05C3-\u05C6]/g;

  function caretAt(x, y) {
    if (document.caretPositionFromPoint) {
      var pos = document.caretPositionFromPoint(x, y);
      return pos ? { node: pos.offsetNode, offset: pos.offset } : null;
    }
    if (document.caretRangeFromPoint) {
      var range = document.caretRangeFromPoint(x, y);
      return range ? { node: range.startContainer, offset: range.startOffset } : null;
    }
    return null;
  }

  function textOffsetIn(container, node, offset) {
    if (node.nodeType !== Node.TEXT_NODE || !container.contains(node)) return -1;
    var walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
    var before = 0;
    while (walker.nextNode()) {
      if (walker.currentNode === node) return before + offset;
      before += walker.currentNode.nodeValue.length;
    }
    return -1;
  }

  function wordAt(text, offset) {
    var start = offset;
    var end = offset;
    while (start > 0 && WORD_CHAR.test(text.charAt(start - 1))) start--;
    while (end < text.length && WORD_CHAR.test(text.charAt(end))) end++;
    return text.slice(start, end);
  }

  results.addEventListener("click", function (event) {
    var text = event.target.closest(".kwic:not([lang='en']), .paragraph-text");
    if (!text) return;
    var selection = window.getSelection();
    if (selection && !selection.isCollapsed) return; // selecting text to copy, not tapping
    var caret = caretAt(event.clientX, event.clientY);
    if (!caret) return;
    var at = textOffsetIn(text, caret.node, caret.offset);
    if (at < 0) return;
    var word = wordAt(text.textContent, at).replace(CANTILLATION, "");
    if (word) runSearch(word);
  });

  function runSearch(query, pushHash) {
    query = (query || "").trim();
    if (!query) {
      input.focus();
      return;
    }

    matchSearchLang(query);
    input.value = query;
    autosizeInput();
    if (pushHash !== false) {
      var encoded = "#q=" + encodeURIComponent(query);
      if (location.hash !== encoded) history.pushState(null, "", encoded);
    }

    if (inFlight) inFlight.abort();
    var controller = new AbortController();
    inFlight = controller;
    searchAnswer = null;

    submit.disabled = true;
    results.setAttribute("aria-busy", "true");
    renderSkeleton();
    var disarmWaking = armWaking();

    // Snapshotted so a later "show more" click on this render keeps
    // requesting with the same context/filter, even if the steppers or the
    // unit filter change in the meantime for the *next* search.
    var snapshot = { before: before, after: after, unit: unitSelect.value, book: selectedBook, lang: searchLang() };

    var params = new URLSearchParams({
      q: query,
      before: String(snapshot.before),
      after: String(snapshot.after),
      limit: String(PAGE_SIZE),
    });
    if (snapshot.unit) params.set("unit", snapshot.unit);
    if (snapshot.book) params.set("book", snapshot.book);
    if (snapshot.lang === "en") params.set("lang", "en");

    apiFetch("/api/search?" + params.toString(), { signal: controller.signal })
      .then(function (response) {
        return response.json().then(function (body) {
          if (!response.ok) {
            var message = (body.code && t(locale, "error.code." + body.code)) || t(locale, "error.generic");
            throw new Error(message);
          }
          return body;
        });
      })
      .then(function (data) {
        lastSearchData = data;
        lastSearchQuery = query;
        lastSnapshot = snapshot;
        render(data, snapshot);
        rememberRecentSearch();
        syncSearchSaveButton();
        results.scrollIntoView({ behavior: "smooth", block: "start" });
      })
      .catch(function (error) {
        if (error.name === "AbortError") return;
        lastSearchData = null;
        syncSearchSaveButton();
        results.innerHTML = "";
        results.appendChild(errorNotice(error));
      })
      .then(function () {
        if (inFlight === controller) {
          inFlight = null;
          submit.disabled = false;
          results.setAttribute("aria-busy", "false");
        }
        disarmWaking();
        syncClearButton();
      });
  }

  // --- Reading -------------------------------------------------------------
  //
  // One chapter of a book at a time (GET /api/read), with the pages on either side one
  // step away. Every book can be read, whether or not it can be searched. The place is in
  // the address (#/read/<book>/<unit>/<page>) and the last one read is kept on the device.

  var READ_STORAGE_KEY = "helech-va-ruach:read";
  var readerEl = document.getElementById("reader");
  var readerBookSelect = document.getElementById("reader-book");
  var readerUnitSelect = document.getElementById("reader-unit");
  var readerPick = document.getElementById("reader-pick");
  var readerCitation = document.getElementById("reader-citation");
  var readerCitationRest = document.getElementById("reader-citation-rest");
  var readerText = document.getElementById("reader-text");
  var readerSteps = ReaderSteps.create(readerEl); // static/reader-steps.js
  var readerSearchForm = document.getElementById("reader-search-form");
  var readerSearchInput = document.getElementById("reader-search-input");
  var readerSearchResults = document.getElementById("reader-search-results");
  var readerHighlight = null; // the ref of the section a search result named, until it is shown
  var readerBooks = null; // /library.json, else GET /api/library
  var readerUnits = {}; // book id -> GET /api/read/units, once asked for
  var readerPosition = null; // {book, unit, page} on screen
  var readerData = null; // the last page shown, kept so a language switch can relabel it
  var readerNavigation = { prev: null, next: null };
  var READ_COMMENTARIES_KEY = "helech-va-ruach:read-commentaries";
  var readerCommentariesEl = document.getElementById("reader-commentaries");
  var readerCommentariesPanel = document.getElementById("reader-commentaries-panel");
  var readerNotes = {}; // the section number -> the box its commentaries go in
  var readerUnaligned = null; // the box for comments that match no section

  var HEBREW_ONES = ["", "א", "ב", "ג", "ד", "ה", "ו", "ז", "ח", "ט"];
  var HEBREW_TENS = ["", "י", "כ", "ל", "מ", "נ", "ס", "ע", "פ", "צ"];
  var HEBREW_HUNDREDS = ["", "ק", "ר", "ש", "ת"];

  // Hebrew numerals, as the server writes them: 15 and 16 are ט״ו and ט״ז, not the divine name.
  function hebrewNumeral(value) {
    if (value >= 1000) return String(value);
    var letters = [];
    var rest = value;
    while (rest >= 400) {
      letters.push("ת");
      rest -= 400;
    }
    if (rest >= 100) {
      letters.push(HEBREW_HUNDREDS[Math.floor(rest / 100)]);
      rest %= 100;
    }
    if (rest === 15) letters.push("ט", "ו");
    else if (rest === 16) letters.push("ט", "ז");
    else {
      if (rest >= 10) letters.push(HEBREW_TENS[Math.floor(rest / 10)]);
      if (rest % 10) letters.push(HEBREW_ONES[rest % 10]);
    }
    return letters.length > 1
      ? letters.slice(0, -1).join("") + "״" + letters[letters.length - 1]
      : letters[0] + "׳";
  }

  function readerHash(position) {
    return "#/read/" + [position.book, position.unit, position.page].map(encodeURIComponent).join("/");
  }

  function readerPositionFromHash() {
    var match = /^#\/read\/([^/]+)\/([^/]+)\/(\d+)$/.exec(location.hash);
    if (!match) return null;
    try {
      return { book: decodeURIComponent(match[1]), unit: decodeURIComponent(match[2]), page: Number(match[3]) };
    } catch (err) {
      return null; // a link with a broken escape
    }
  }

  function loadReaderPosition() {
    try {
      var saved = JSON.parse(localStorage.getItem(READ_STORAGE_KEY));
      if (saved && typeof saved.book === "string" && typeof saved.unit === "string" && Number.isInteger(saved.page)) {
        return saved;
      }
    } catch (err) {
      /* nothing kept, or storage is blocked */
    }
    return null;
  }

  function saveReaderPosition(position) {
    try {
      localStorage.setItem(READ_STORAGE_KEY, JSON.stringify(position));
    } catch (err) {
      /* the place is not remembered; reading still works */
    }
  }

  function loadReaderCommentaries() {
    try {
      var saved = JSON.parse(localStorage.getItem(READ_COMMENTARIES_KEY));
      return Array.isArray(saved) ? saved.filter(function (id) { return typeof id === "string"; }) : [];
    } catch (err) {
      return [];
    }
  }

  function saveReaderCommentaries(ids) {
    try {
      localStorage.setItem(READ_COMMENTARIES_KEY, JSON.stringify(ids));
    } catch (err) {
      /* the choice holds until the page is reloaded */
    }
  }

  function chosenReaderCommentaries() {
    var ids = loadReaderCommentaries();
    return ((readerData && readerData.commentaries) || []).filter(function (c) { return ids.indexOf(c.id) !== -1; });
  }

  // The commentaries on this unit, as checkboxes. The choice is kept for every book and unit.
  function syncReaderCommentaries() {
    var available = (readerData && readerData.commentaries) || [];
    readerCommentariesEl.hidden = !available.length;
    readerCommentariesPanel.textContent = "";
    var chosen = loadReaderCommentaries();
    available.forEach(function (commentary) {
      var label = el("label", "reader-commentary-option");
      var box = document.createElement("input");
      box.type = "checkbox";
      box.checked = chosen.indexOf(commentary.id) !== -1;
      box.addEventListener("change", function () {
        var ids = loadReaderCommentaries().filter(function (id) { return id !== commentary.id; });
        if (box.checked) ids.push(commentary.id);
        saveReaderCommentaries(ids);
        renderReaderCommentaries();
      });
      label.appendChild(box);
      label.appendChild(document.createTextNode(" " + localizedName(commentary.he, commentary.en)));
      readerCommentariesPanel.appendChild(label);
    });
  }

  // The panel floats over the page, so a tap anywhere else puts it away.
  document.addEventListener("click", function (event) {
    if (readerCommentariesEl.open && !readerCommentariesEl.contains(event.target)) {
      readerCommentariesEl.open = false;
    }
  });

  function commentParagraph(comment) {
    var paragraph = el("p", "reader-comment");
    if (comment.label) paragraph.appendChild(el("span", "reader-label", comment.label + " "));
    paragraph.appendChild(el("span", "reader-words", comment.text));
    return paragraph;
  }

  function commentBox(commentary, comments) {
    var box = document.createElement("details");
    box.className = "paragraph reader-note";
    box.appendChild(el("summary", null, localizedName(commentary.he, commentary.en) + " (" + comments.length + ")"));
    comments.forEach(function (comment) { box.appendChild(commentParagraph(comment)); });
    return box;
  }

  // Shows one commentary under the sections it is on; comments that match no section go in a
  // box at the top of the page with a note, rather than under a section they are not on.
  function showReaderCommentary(commentary, body) {
    Object.keys(body.bySection).forEach(function (section) {
      if (readerNotes[section]) readerNotes[section].appendChild(commentBox(commentary, body.bySection[section]));
    });
    if (body.unaligned.length) {
      var box = commentBox(commentary, body.unaligned);
      readerUnaligned.appendChild(el("p", "attribution", t(locale, "reader.unaligned")));
      readerUnaligned.appendChild(box);
    }
    var credit = t(locale, "reader.commentaryCredit", {
      name: localizedName(commentary.he, commentary.en),
      source: body.commentary.textSource,
      license: body.commentary.license,
    });
    readerText.appendChild(el("p", "attribution reader-commentary-credit", credit));
  }

  // A commentary on a page as the server gave it, kept for the session and, with a saved page, on the
  // device: the key is the commentary and the page.
  var readerCommentaryCache = {};

  function commentaryCacheKey(commentary, position) {
    return commentary.id + "|" + savedKey(position);
  }

  function fetchReaderCommentary(commentary, position) {
    var key = commentaryCacheKey(commentary, position);
    if (readerCommentaryCache[key]) return Promise.resolve(readerCommentaryCache[key]);
    var params = new URLSearchParams({
      book: position.book,
      unit: position.unit,
      page: String(position.page),
      commentary: commentary.id,
    });
    return apiFetch("/api/read/commentary?" + params.toString())
      .then(function (r) {
        return r.json().then(function (body) {
          if (!r.ok) throw new Error(codeMessage(body) || body.error || t(locale, "error.generic"));
          return body;
        });
      })
      .then(function (body) {
        readerCommentaryCache[key] = body;
        return body;
      });
  }

  // Loads each chosen commentary for the page on screen. A slow answer for a page the reader
  // has since left is dropped.
  function renderReaderCommentaries() {
    Object.keys(readerNotes).forEach(function (key) { readerNotes[key].textContent = ""; });
    readerUnaligned.textContent = "";
    readerText.querySelectorAll(".reader-commentary-credit").forEach(function (node) { node.remove(); });
    var data = readerData;
    chosenReaderCommentaries().forEach(function (commentary) {
      fetchReaderCommentary(commentary, readerPosition)
        .then(function (body) {
          if (data === readerData) showReaderCommentary(commentary, body);
        })
        .catch(function () {
          if (data === readerData) readerUnaligned.appendChild(el("p", "attribution", t(locale, "reader.commentaryError")));
        });
    });
  }

  function readerBookInfo(id) {
    return (readerBooks || []).filter(function (book) { return book.id === id; })[0] || null;
  }

  function readerUnitInfo(book, he) {
    return ((readerUnits[book] || {}).units || []).filter(function (unit) { return unit.he === he; })[0] || null;
  }

  // What is on screen, in numbers: the open book and unit, then the whole library by group.
  // Everything comes from /api/library and /api/read/units, which the reader already holds.
  var readerInfoDialog = document.getElementById("reader-info-dialog");
  var readerInfoBody = document.getElementById("reader-info-body");

  function infoLine(label, value) {
    var line = el("p", "reader-info-line");
    line.appendChild(el("strong", null, label + ": "));
    line.appendChild(document.createTextNode(value));
    return line;
  }

  var INFO_UNITS_SHOWN = 12;

  // The parts of the open book, each with how many chapters (or blocks) it has; a long list is cut short.
  function unitsList(units) {
    var wrap = el("div", "reader-info-units");
    wrap.appendChild(el("strong", null, t(locale, "info.unitsList")));
    var list = el("ul", "reader-info-list");
    units.slice(0, INFO_UNITS_SHOWN).forEach(function (unit) {
      var key = unit.pageKind === "chapter" ? "info.unitChapters" : "info.unitBlocks";
      list.appendChild(el("li", null, localizedName(unit.he, unit.en) + " — " + t(locale, key, { n: unit.pages.length })));
    });
    if (units.length > INFO_UNITS_SHOWN) {
      list.appendChild(el("li", null, t(locale, "info.moreUnits", { n: units.length - INFO_UNITS_SHOWN })));
    }
    wrap.appendChild(list);
    return wrap;
  }

  function renderReaderInfo() {
    readerInfoBody.textContent = "";
    var book = readerData ? readerBookInfo(readerData.book.id) : null;
    if (book) {
      readerInfoBody.appendChild(el("h3", null, localizedName(book.he, book.en)));
      if (book.author) readerInfoBody.appendChild(infoLine(t(locale, "info.author"), localizedName(book.author.he, book.author.en)));
      readerInfoBody.appendChild(infoLine(t(locale, "info.group"), localizedName(book.group.he, book.group.en)));
      readerInfoBody.appendChild(infoLine(t(locale, "info.period"), t(locale, "period." + book.period)));
      var units = (readerUnits[book.id] || {}).units;
      if (units) readerInfoBody.appendChild(infoLine(t(locale, "info.units"), String(units.length)));
      var unit = readerUnitInfo(book.id, readerData.unit.he);
      if (unit) readerInfoBody.appendChild(infoLine(t(locale, "info.pages"), String(unit.pages.length)));
      if (units && units.length > 1) readerInfoBody.appendChild(unitsList(units));
    }
    if (!readerBooks) return;
    readerInfoBody.appendChild(el("h3", null, t(locale, "info.library")));
    readerInfoBody.appendChild(el("p", "reader-info-line", t(locale, "info.libraryTotal", { n: readerBooks.length })));
    var groups = [];
    readerBooks.forEach(function (item) {
      var group = groups.filter(function (entry) { return entry.he === item.group.he; })[0];
      if (!group) {
        group = { he: item.group.he, en: item.group.en, count: 0 };
        groups.push(group);
      }
      group.count += 1;
    });
    var list = el("ul", "reader-info-list");
    groups.forEach(function (group) {
      list.appendChild(el("li", null, localizedName(group.he, group.en) + " — " + t(locale, "info.booksCount", { n: group.count })));
    });
    readerInfoBody.appendChild(list);
  }

  document.getElementById("reader-info").addEventListener("click", function () {
    renderReaderInfo();
    readerInfoDialog.showModal();
  });

  // The reader has three fields of study; the commentaries sit with הלכה, whose books they explain.
  var readerGroupButtons = Array.prototype.slice.call(document.querySelectorAll(".reader-group"));
  var readerGroup = "halakha";

  function readerGroupOf(book) {
    return book.group.id === "commentary" ? "halakha" : book.group.id;
  }

  function markReaderGroup() {
    readerGroupButtons.forEach(function (button) {
      var active = button.getAttribute("data-group") === readerGroup;
      button.setAttribute("aria-selected", active ? "true" : "false");
      button.classList.toggle("is-active", active);
    });
  }

  // The library's shelves, earliest first (the keys are app/books.py PERIODS); books written in a period
  // are listed under it by name. A book with no period is put last.
  var READER_PERIODS = ["sages", "geonim", "rishonim", "achronim", "modern", "contemporary", "other"];

  // The shelves of the books in the field on screen: the central ones first, in the order the catalog gives
  // them, then the rest by period and, within a period, by name.
  function readerShelves() {
    var core = [];
    var shelves = {};
    readerBooks.filter(function (book) { return readerGroupOf(book) === readerGroup; }).forEach(function (book) {
      if (book.core) {
        core.push(book);
        return;
      }
      var period = READER_PERIODS.indexOf(book.period) === -1 ? "other" : book.period;
      (shelves[period] = shelves[period] || []).push(book);
    });
    var result = [];
    if (core.length) {
      result.push({ label: t(locale, "period.core"), books: core.sort(function (a, b) { return a.core - b.core; }) });
    }
    READER_PERIODS.forEach(function (period) {
      if (!shelves[period]) return;
      result.push({
        label: t(locale, "period." + period),
        books: shelves[period].sort(function (a, b) {
          return localizedName(a.he, a.en).localeCompare(localizedName(b.he, b.en), locale);
        }),
      });
    });
    return result;
  }

  // The same books, by author: one shelf to an author, the authors by name, and the books of an author
  // by name; the books whose author is not known come last.
  var readerBookView = "topic"; // "topic" (central books, then periods) or "author"

  function authorSortKey(author) {
    return localizedName(author.he, author.en).replace(/^(רבי|הרב|רבינו|רבנו) /, "");
  }

  function readerShelvesByAuthor() {
    var byAuthor = {};
    var unknown = [];
    readerBooks.filter(function (book) { return readerGroupOf(book) === readerGroup; }).forEach(function (book) {
      if (!book.author) {
        unknown.push(book);
        return;
      }
      (byAuthor[book.author.en] = byAuthor[book.author.en] || { author: book.author, books: [] }).books.push(book);
    });
    var byName = function (a, b) {
      return localizedName(a.he, a.en).localeCompare(localizedName(b.he, b.en), locale);
    };
    var shelves = Object.keys(byAuthor).map(function (key) { return byAuthor[key]; }).sort(function (a, b) {
      return authorSortKey(a.author).localeCompare(authorSortKey(b.author), locale);
    }).map(function (entry) {
      return { label: localizedName(entry.author.he, entry.author.en), books: entry.books.sort(byName) };
    });
    if (unknown.length) shelves.push({ label: t(locale, "reader.authorUnknown"), books: unknown.sort(byName) });
    return shelves;
  }

  function populateReaderBooks() {
    readerBookSelect.textContent = "";
    markReaderGroup();
    readerShelves().forEach(function (shelf) {
      var group = document.createElement("optgroup");
      group.label = shelf.label;
      shelf.books.forEach(function (book) {
        var option = document.createElement("option");
        option.value = book.id;
        option.textContent = localizedName(book.he, book.en);
        group.appendChild(option);
      });
      readerBookSelect.appendChild(group);
    });
    syncBookButton();
  }

  // --- The book picker: the list of books, with a box to find one by name ---------------------------

  var readerBookButton = document.getElementById("reader-book-button");
  var readerBookPanel = document.getElementById("reader-book-panel");
  var readerBookFilter = document.getElementById("reader-book-filter");
  var readerBookList = document.getElementById("reader-book-list");

  // A name for comparing: lower case, without quotation marks and spaces, so "חפץ חיים" finds
  // "חפץ-חיים" and "רמב\"ם" finds "רמבם".
  function bookNameKey(name) {
    return name.toLowerCase().replace(/["'״׳\-\s]/g, "");
  }

  function syncBookButton() {
    var chosen = readerBookSelect.options[readerBookSelect.selectedIndex];
    readerBookButton.textContent = chosen ? chosen.textContent : "";
  }

  // The books of the other fields, one shelf a field: a book looked for by name is found wherever it is.
  function otherFieldShelves() {
    return readerGroupButtons.map(function (button) { return button.getAttribute("data-group"); })
      .filter(function (group) { return group !== readerGroup; })
      .map(function (group) {
        return {
          label: t(locale, "reader.group." + group),
          books: readerBooks.filter(function (book) { return readerGroupOf(book) === group; }),
        };
      });
  }

  function renderBookPanel() {
    var wanted = bookNameKey(readerBookFilter.value);
    readerBookList.textContent = "";
    var any = false;
    var shelves = readerBookView === "author" ? readerShelvesByAuthor() : readerShelves();
    (wanted ? shelves.concat(otherFieldShelves()) : shelves).forEach(function (shelf) {
      var found = shelf.books.filter(function (book) {
        var author = book.author ? [book.author.he, book.author.en] : [];
        return !wanted || [book.he, book.en || ""].concat(book.aliases || [], author).some(function (name) {
          return bookNameKey(name).indexOf(wanted) !== -1;
        });
      });
      if (!found.length) return;
      any = true;
      readerBookList.appendChild(el("p", "book-picker-shelf", shelf.label));
      found.forEach(function (book) {
        var item = el("button", "book-picker-item", localizedName(book.he, book.en));
        item.type = "button";
        item.setAttribute("aria-current", String(book.id === readerBookSelect.value));
        item.addEventListener("click", function () { chooseBook(book); });
        readerBookList.appendChild(item);
      });
    });
    if (!any) readerBookList.appendChild(el("p", "book-picker-empty", t(locale, "reader.noBook")));
  }

  function closeBookPanel() {
    readerBookPanel.hidden = true;
    readerBookButton.setAttribute("aria-expanded", "false");
  }

  function chooseBook(book) {
    if (readerGroupOf(book) !== readerGroup) {
      readerGroup = readerGroupOf(book);
      populateReaderBooks();
    }
    readerBookSelect.value = book.id;
    syncBookButton();
    closeBookPanel();
    readerBookSelect.dispatchEvent(new Event("change"));
  }

  readerBookButton.addEventListener("click", function () {
    if (!readerBookPanel.hidden) {
      closeBookPanel();
      return;
    }
    readerBookFilter.value = "";
    renderBookPanel();
    readerBookPanel.hidden = false;
    readerBookButton.setAttribute("aria-expanded", "true");
    focusWhereTypingIsLikely(readerBookFilter);
  });

  readerBookFilter.addEventListener("input", renderBookPanel);

  Array.prototype.forEach.call(document.querySelectorAll("#reader-book-view button"), function (button) {
    button.addEventListener("click", function () {
      readerBookView = button.getAttribute("data-view");
      Array.prototype.forEach.call(document.querySelectorAll("#reader-book-view button"), function (other) {
        other.setAttribute("aria-pressed", String(other === button));
      });
      renderBookPanel();
      focusWhereTypingIsLikely(readerBookFilter);
    });
  });

  readerBookFilter.addEventListener("keydown", function (event) {
    if (event.key === "Enter") {
      event.preventDefault();
      var first = readerBookList.querySelector(".book-picker-item");
      if (first) first.click();
    } else if (event.key === "Escape") {
      closeBookPanel();
      readerBookButton.focus();
    }
  });

  document.addEventListener("click", function (event) {
    if (!readerBookPanel.hidden && !document.getElementById("reader-book-picker").contains(event.target)) closeBookPanel();
  });

  // The list is already grouped under the work's name, so an option drops it: what is
  // left is what tells the units apart, and fits the narrow select.
  function unitLabel(unit) {
    var prefix = unit.workHe + ", ";
    if (unit.he === unit.workHe) return localizedName(unit.workHe, unit.workEn);
    return unit.he.indexOf(prefix) === 0 ? unit.he.slice(prefix.length) : unit.he;
  }

  // The unit picker appears only for a book with more than one unit.
  function populateReaderUnits(book) {
    var units = readerUnits[book].units;
    readerUnitSelect.textContent = "";
    var byWork = {};
    units.forEach(function (unit) {
      var key = unit.workHe;
      if (!byWork[key]) {
        byWork[key] = document.createElement("optgroup");
        byWork[key].label = localizedName(unit.workHe, unit.workEn);
        readerUnitSelect.appendChild(byWork[key]);
      }
      var option = document.createElement("option");
      option.value = unit.he;
      option.textContent = unitLabel(unit);
      option.title = unit.he;
      byWork[key].appendChild(option);
    });
    readerUnitSelect.hidden = units.length < 2;
    // A name too long for half a row gets a row of its own, so it is read in full.
  }

  function populateReaderPages(book, unitHe) {
    var unit = readerUnitInfo(book, unitHe);
    readerPick.textContent = "";
    unit.pages.forEach(function (page) {
      var option = document.createElement("option");
      option.value = String(page);
      option.textContent = hebrewNumeral(page);
      readerPick.appendChild(option);
    });
  }

  function syncReaderPickers(position) {
    var info = readerBookInfo(position.book);
    if (info && readerGroupOf(info) !== readerGroup) {
      readerGroup = readerGroupOf(info);
      populateReaderBooks();
    }
    readerBookSelect.value = position.book;
    syncBookButton();
    populateReaderUnits(position.book);
    readerUnitSelect.value = position.unit;
    readerUnitSelect.title = position.unit;
    populateReaderPages(position.book, position.unit);
    readerPick.value = String(position.page);
  }

  // Where a button goes: {unit, page} -> its names, the fullest first (static/reader-steps.js takes the first that
  // fits). The book is the one that is open, so its name is left out: "אורח חיים ב".
  function neighborNames(data, target) {
    if (!target) return null;
    var inHebrew = locale === "he";
    var unit = readerUnitInfo(data.book.id, target.unit);
    var part = (unit && !inHebrew && unit.en) || target.unit;
    var number = unit && unit.pages.length < 2 ? "" : " " + (inHebrew ? hebrewNumeral(target.page).replace("׳", "") : target.page);
    var name = PageName.split(part + number, part, inHebrew ? data.book.he : data.book.en);
    var full = name.rest || name.book;
    var names = [full, full.slice(full.lastIndexOf(", ") + 1).trim()];
    // Within one part the chapter alone is enough.
    if (target.unit === data.unit.he && number) names.push(t(locale, "reader.page") + number);
    return names;
  }

  // Sites and apps that go further with the same texts, shown folded under the page. External addresses,
  // fixed here: nothing in a link or a response chooses where these go.
  var STUDY_LINKS = [
    ["sefariaApp", "https://www.sefaria.org/app"],
    ["hebrewBooks", "https://hebrewbooks.org"],
    ["wikisource", "https://he.wikisource.org"],
  ];

  function appendStudyLinks() {
    var fold = el("details", "study-links");
    fold.appendChild(el("summary", null, t(locale, "reader.moreStudy")));
    var list = el("ul", "settings-apps");
    STUDY_LINKS.forEach(function (link) {
      var item = el("li");
      var anchor = el("a");
      anchor.href = link[1];
      anchor.target = "_blank";
      anchor.rel = "noopener noreferrer";
      anchor.appendChild(el("span", "settings-app-name", t(locale, "studyLink." + link[0])));
      item.appendChild(anchor);
      list.appendChild(item);
    });
    fold.appendChild(list);
    readerText.appendChild(fold);
  }

  var readerTranslationCache = {};

  // Which language the text is read in, where there is a translation: the one the page is in, until
  // the visitor picks the other, which holds until the page language changes.
  var SHOW_NUMBERS_KEY = "helech-va-ruach:show-numbers";

  // The numbers under a page's title (place, size) can be switched off in the settings.
  function showNumbers() {
    try {
      return localStorage.getItem(SHOW_NUMBERS_KEY) === "1";
    } catch (err) {
      return false; // storage blocked: the default stands
    }
  }

  function syncShowNumbers() {
    document.body.classList.toggle("hide-numbers", !showNumbers());
    document.getElementById("show-numbers").checked = showNumbers();
  }

  document.getElementById("show-numbers").addEventListener("change", function (event) {
    try {
      localStorage.setItem(SHOW_NUMBERS_KEY, event.target.checked ? "1" : "0");
    } catch (err) { /* not remembered */ }
    syncShowNumbers();
  });
  syncShowNumbers();

  var TEXT_LANG_KEY = "helech-va-ruach:text-lang";

  function textLang() {
    if (locale === "he") return "he";
    try {
      var stored = localStorage.getItem(TEXT_LANG_KEY);
      if (stored === "he" || stored === "en") return stored;
    } catch (err) { /* storage blocked: the default stands */ }
    return "en";
  }

  function setTextLang(lang) {
    try {
      localStorage.setItem(TEXT_LANG_KEY, lang);
    } catch (err) { /* not remembered */ }
  }

  function forgetTextLang() {
    try {
      localStorage.removeItem(TEXT_LANG_KEY);
    } catch (err) { /* nothing to forget */ }
  }

  // Hebrew | English, shown over a page that has both.
  function textLangSwitch(onChange) {
    var group = el("div", "text-lang-switch");
    group.setAttribute("role", "group");
    group.setAttribute("aria-label", t(locale, "reader.textLanguage"));
    [["he", "עברית"], ["en", "English"]].forEach(function (option) {
      var button = el("button", "text-lang-btn", option[1]);
      button.type = "button";
      var active = textLang() === option[0];
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", active ? "true" : "false");
      button.addEventListener("click", function () {
        if (textLang() === option[0]) return;
        setTextLang(option[0]);
        onChange();
      });
      group.appendChild(button);
    });
    return group;
  }

  // One page's English, fetched once: the reader and the result cards ask for the same pages.
  function pageTranslation(book, unit, page) {
    var key = book + "|" + unit + "|" + page;
    if (!readerTranslationCache[key]) {
      var params = new URLSearchParams({ book: book, unit: unit, page: String(page) });
      readerTranslationCache[key] = apiFetch("/api/read/translation?" + params.toString()).then(function (r) {
        if (!r.ok) throw new Error("translation " + r.status);
        return r.json();
      }).catch(function (err) {
        delete readerTranslationCache[key];
        throw err;
      });
    }
    return readerTranslationCache[key];
  }

  // Where the page has an English translation, a switch between it and the Hebrew; the English
  // replaces each section it has the same ref for while it is chosen. A page without one stays in
  // Hebrew.
  function showReaderTranslation(data) {
    if (locale === "he") return;
    pageTranslation(data.book.id, data.unit.he, data.page).then(function (loaded) {
      if (readerData !== data || !loaded.sections.length) return;
      readerText.insertBefore(textLangSwitch(function () { renderReaderPage(data); }), readerText.firstChild);
      if (textLang() !== "en") return;
      loaded.sections.forEach(function (section) {
        var words = readerText.querySelector('.reader-segment[data-ref="' + section.ref.join(".") + '"] .reader-words');
        if (!words) return;
        words.textContent = section.text;
        words.lang = "en";
        words.closest(".reader-segment").dir = "ltr";
      });
      pageCredits(readerText).appendChild(el("p", "attribution", t(locale, "reader.translationCredit", { license: loaded.license || "" })));
    }).catch(function () { /* the Hebrew stays, as it came with the page */ });
  }

  // Where the open page sits among its unit's pages and how much there is to read, as a quiet line.
  function positionNote(data) {
    var unit = readerUnitInfo(data.book.id, data.unit.he);
    var parts = [];
    var at = unit ? unit.pages.indexOf(data.page) : -1;
    if (at !== -1) parts.push(t(locale, "reader.position.of", { n: at + 1, total: unit.pages.length }));
    var words = data.sections.reduce(function (sum, section) {
      return sum + section.text.split(/\s+/).filter(Boolean).length;
    }, 0);
    if (words) {
      parts.push(t(locale, "reader.position.words", { n: words }));
    }
    var learned = unit ? learnedInUnit(data.book.id, data.unit.he) : 0;
    if (learned) parts.push(t(locale, "reader.position.learned", { n: learned, total: unit.pages.length }));
    var streak = learningStreak(learnedDays(), new Date());
    if (streak >= 2) parts.push(t(locale, "reader.position.streak", { n: streak }));
    if (!parts.length) return null;
    var note = el("p", "reader-position", parts.join(" · "));
    return note;
  }

  // The local dates (YYYY-MM-DD) on which a page was marked as learned.
  function learnedDays() {
    var days = new Set();
    Object.values(readLearnedPages()).forEach(function (mark) {
      var when = new Date(mark);
      if (!isNaN(when.getTime())) days.add(localDateKey(when));
    });
    return days;
  }

  function localDateKey(date) {
    return date.getFullYear() + "-" + String(date.getMonth() + 1).padStart(2, "0") + "-" + String(date.getDate()).padStart(2, "0");
  }

  // Consecutive days with something learned, ending today (or yesterday, while today is still open).
  function learningStreak(days, today) {
    var cursor = new Date(today.getFullYear(), today.getMonth(), today.getDate());
    if (!days.has(localDateKey(cursor))) cursor.setDate(cursor.getDate() - 1);
    var streak = 0;
    while (days.has(localDateKey(cursor))) {
      streak += 1;
      cursor.setDate(cursor.getDate() - 1);
    }
    return streak;
  }

  // A thin bar at the top of the screen showing how far down the open page the visitor is. It follows
  // the "show numbers" setting.
  // The book and chapter stay in view at the top once the title has scrolled away; a tap goes back up.
  var citeBar = el("button", "reader-cite-bar");
  citeBar.type = "button";
  citeBar.hidden = true;
  document.body.appendChild(citeBar);
  var citeFrame = 0;

  function updateCiteBar() {
    citeFrame = 0;
    var title = document.getElementById("reader-citation");
    var shown = !!title && title.offsetParent !== null && title.textContent !== "" && title.getBoundingClientRect().bottom < 0;
    citeBar.hidden = !shown;
    if (shown) {
      citeBar.textContent = title.textContent;
      citeBar.lang = title.lang;
      citeBar.dir = title.dir;
    }
    if (shown) document.documentElement.style.setProperty("--cite-h", citeBar.offsetHeight + "px");
    else document.documentElement.style.removeProperty("--cite-h");
  }

  citeBar.addEventListener("click", function () {
    document.getElementById("reader-citation").scrollIntoView({ block: "start", behavior: "smooth" });
  });
  ["scroll", "resize"].forEach(function (name) {
    window.addEventListener(name, function () {
      if (!citeFrame) citeFrame = window.requestAnimationFrame(updateCiteBar);
    }, { passive: true });
  });

  var readerProgressEl = el("div", "reader-progress");
  readerProgressEl.hidden = true;
  document.body.appendChild(readerProgressEl);
  var readerProgressFrame = 0;

  function updateReaderProgress() {
    readerProgressFrame = 0;
    var rect = readerText.getBoundingClientRect();
    var active = !readerEl.hidden && showNumbers() && !!readerData && rect.height > window.innerHeight;
    readerProgressEl.hidden = !active;
    if (!active) return;
    // How much of the page has come into view so far: its bottom edge on screen counts as read.
    var fraction = Math.min(1, Math.max(0, (window.innerHeight - rect.top) / rect.height));
    readerProgressEl.style.setProperty("--p", fraction.toFixed(3));
    citeBar.style.setProperty("--p", fraction.toFixed(3));
  }

  window.addEventListener(
    "scroll",
    function () {
      if (!readerProgressFrame) readerProgressFrame = window.requestAnimationFrame(updateReaderProgress);
    },
    { passive: true }
  );

  // Moving between the paragraphs of the open page. A small round button at the foot of the screen,
  // shown only where a page has two or more, opens a panel with big previous and next buttons and the
  // list of paragraphs by their opening words. Whether the panel is open is remembered.
  var PARA_OFFSET = 90;
  var PARAS_OPEN_KEY = "helech-va-ruach:paras-open";
  var paraFab = el("button", "reader-paras-fab");
  var paraPanel = el("div", "reader-paras");
  var paraPrev = el("button", "reader-paras-step", "▲");
  var paraCount = el("button", "reader-paras-count");
  var paraNext = el("button", "reader-paras-step", "▼");
  var paraList = el("div", "reader-para-list");
  var paraRow = el("div", "reader-paras-row");
  [paraFab, paraPrev, paraCount, paraNext].forEach(function (button) { button.type = "button"; });
  paraRow.appendChild(paraPrev);
  paraRow.appendChild(paraCount);
  paraRow.appendChild(paraNext);
  paraPanel.appendChild(paraRow);
  paraPanel.appendChild(paraList);
  paraFab.hidden = true;
  paraPanel.hidden = true;
  paraList.hidden = true;
  document.body.appendChild(paraPanel);
  document.body.appendChild(paraFab);
  var paraFrame = 0;
  var paraOpen = false;
  var paraListFor = null;
  try {
    paraOpen = localStorage.getItem(PARAS_OPEN_KEY) === "1";
  } catch (err) {
    paraOpen = false;
  }

  function readerSegments() {
    return Array.prototype.slice.call(readerText.querySelectorAll(".reader-segment"));
  }

  // The paragraph at the top of the screen: the last one that has reached it.
  function currentParagraph(segments) {
    var at = 0;
    segments.forEach(function (segment, index) {
      if (segment.getBoundingClientRect().top <= PARA_OFFSET) at = index;
    });
    return at;
  }

  // Near the foot of a page the last paragraphs cannot reach the top, so the paragraph the visitor
  // asked for is remembered until they scroll by hand, and the foot of the page counts as the last.
  var paraTarget = null;
  ["wheel", "touchstart", "keydown"].forEach(function (name) {
    window.addEventListener(name, function () { paraTarget = null; }, { passive: true });
  });

  function effectiveParagraph(segments) {
    if (paraTarget !== null) return paraTarget;
    var atFoot = window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 4;
    return atFoot ? segments.length - 1 : currentParagraph(segments);
  }

  function goToParagraph(index) {
    var segments = readerSegments();
    if (!segments[index]) return;
    paraTarget = index;
    updateParagraphBar();
    segments[index].scrollIntoView({ block: "start", behavior: "smooth" });
    flashParagraph(segments[index]);
  }

  // Near the end of a page the paragraph may already be on screen and the page cannot scroll any
  // further: the flash shows which paragraph the jump landed on.
  function flashParagraph(segment) {
    segment.classList.remove("para-flash");
    void segment.offsetWidth; // restarts the animation when the same paragraph is flashed again
    segment.classList.add("para-flash");
    window.setTimeout(function () { segment.classList.remove("para-flash"); }, 1600);
  }

  function fillParagraphList(segments) {
    paraList.textContent = "";
    segments.forEach(function (segment, index) {
      var words = segment.querySelector(".reader-words").textContent.split(/\s+/).filter(Boolean);
      var label = segment.querySelector(".reader-label").textContent;
      var item = el("button", "reader-para-item", (label ? label + " " : "") + words.slice(0, 6).join(" "));
      item.type = "button";
      item.addEventListener("click", function () { goToParagraph(index); });
      paraList.appendChild(item);
    });
    paraListFor = segments[0];
  }

  function updateParagraphBar() {
    paraFrame = 0;
    var segments = readerEl.hidden || !readerData ? [] : readerSegments();
    var shown = segments.length >= 2;
    paraFab.hidden = !shown;
    paraPanel.hidden = !shown || !paraOpen;
    if (!shown) return;
    var at = effectiveParagraph(segments);
    paraFab.textContent = "¶ " + (at + 1);
    paraFab.setAttribute("aria-label", t(locale, "reader.paras.list"));
    paraFab.setAttribute("aria-expanded", String(paraOpen));
    if (paraPanel.hidden) return;
    paraCount.textContent = t(locale, "reader.paras.count", { n: at + 1, total: segments.length });
    paraPrev.disabled = at === 0;
    paraNext.disabled = at === segments.length - 1;
    paraPrev.setAttribute("aria-label", t(locale, "reader.paras.prev"));
    paraNext.setAttribute("aria-label", t(locale, "reader.paras.next"));
    paraCount.setAttribute("aria-label", t(locale, "reader.paras.list"));
    if (paraListFor !== segments[0]) fillParagraphList(segments);
    Array.prototype.forEach.call(paraList.children, function (item, index) {
      item.classList.toggle("is-current", index === at);
    });
  }

  paraPrev.addEventListener("click", function () {
    goToParagraph(effectiveParagraph(readerSegments()) - 1);
  });
  paraNext.addEventListener("click", function () {
    goToParagraph(effectiveParagraph(readerSegments()) + 1);
  });
  paraCount.addEventListener("click", function () {
    paraList.hidden = !paraList.hidden;
  });
  paraFab.addEventListener("click", function () {
    paraOpen = !paraOpen;
    try {
      localStorage.setItem(PARAS_OPEN_KEY, paraOpen ? "1" : "0");
    } catch (err) {
      /* it holds until the page is reloaded */
    }
    updateParagraphBar();
  });
  // A page drawn, or the reader shown or hidden, changes whether the button is there.
  var paraObserver = new MutationObserver(function () {
    if (!paraFrame) paraFrame = window.requestAnimationFrame(updateParagraphBar);
  });
  paraObserver.observe(readerText, { childList: true });
  paraObserver.observe(readerEl, { attributes: true, attributeFilter: ["hidden"] });
  window.addEventListener(
    "scroll",
    function () {
      if (!paraFrame) paraFrame = window.requestAnimationFrame(updateParagraphBar);
    },
    { passive: true }
  );

  // How many pages of a unit are marked as learned; the keys are "book|unit|page".
  function learnedInUnit(bookId, unitHe) {
    var learned = readLearnedPages();
    return Object.keys(learned).filter(function (key) { return learned[key] && key.indexOf(bookId + "|" + unitHe + "|") === 0; }).length;
  }

  // The "learned" count in the position line follows the button.
  function refreshPositionNote() {
    var current = readerText.querySelector(".reader-position");
    var fresh = readerData && current ? positionNote(readerData) : null;
    if (fresh) current.replaceWith(fresh);
    updateReaderProgress();
  }

  // The Shulchan Arukh's seif has the Rema's glosses inside it, each opened by the word "הגה" and ended
  // by the next colon. They are set apart so that the Mechaber's words and the Rema's read as two voices.
  var GLOSS = /(^|\s)(הגה\s[^:]*:?)/g;

  function appendWithGlosses(target, text) {
    var last = 0;
    var match;
    GLOSS.lastIndex = 0;
    while ((match = GLOSS.exec(text)) !== null) {
      var start = match.index + match[1].length;
      if (start > last) target.appendChild(document.createTextNode(text.slice(last, start)));
      var gloss = el("span", "reader-rema");
      gloss.appendChild(el("span", "reader-rema-label", "הגה"));
      gloss.appendChild(document.createTextNode(match[2].slice(3)));
      target.appendChild(gloss);
      last = start + match[2].length;
    }
    if (last < text.length) target.appendChild(document.createTextNode(text.slice(last)));
  }

  // Some books (Peninei Halakhah) split a section into paragraphs, and each carries the section's
  // letter: only the first of them shows it (static/styles.css), unless a later one is marked.
  function continuesSection(previous, section) {
    return !!previous && previous.label === section.label && section.ref.length > 2 &&
      previous.ref.slice(0, -1).join(".") === section.ref.slice(0, -1).join(".");
  }

  // The heading holds the whole name, for a screen reader and for sharing. What stands under the buttons is
  // drawn again below it (static/page-name.js), so the heading keeps it out of sight.
  function writeCitation(data) {
    var inHebrew = locale === "he";
    var name = inHebrew ? data.citation : data.citationEn;
    var parts = inHebrew ? PageName.split(name, data.unit.he, data.book.he) : PageName.split(name, data.unit.en, data.book.en);
    readerCitation.textContent = parts.book;
    if (parts.rest) readerCitation.appendChild(el("span", "reader-citation-unseen", name.slice(parts.book.length)));
    readerCitationRest.textContent = parts.rest;
    readerCitationRest.hidden = !parts.rest;
    [readerCitation, readerCitationRest].forEach(function (node) {
      node.lang = inHebrew ? "he" : "en";
      node.dir = inHebrew ? "rtl" : "ltr";
    });
  }

  function renderReaderPage(data) {
    readerData = data;
    paraTarget = null;
    readerNavigation = { prev: data.prev, next: data.next };
    writeCitation(data);
    readerText.textContent = "";
    var position = positionNote(data);
    if (position) readerText.appendChild(position);
    updateReaderProgress();
    readerNotes = {};
    readerUnaligned = el("div", "reader-unaligned");
    readerText.appendChild(readerUnaligned);
    data.sections.forEach(function (section, index) {
      var paragraph = el("p", "reader-segment");
      if (readerHighlight && readerHighlight.join(",") === section.ref.join(",")) {
        paragraph.className += " reader-hit";
        paragraph.id = "reader-hit";
      }
      var repeated = continuesSection(data.sections[index - 1], section);
      paragraph.appendChild(el("span", "reader-label" + (repeated ? " is-repeated" : ""), section.label));
      paragraph.appendChild(document.createTextNode(" "));
      var words = el("span", "reader-words");
      if (data.book.id === "shulchan-arukh") appendWithGlosses(words, section.text);
      else words.textContent = section.text;
      paragraph.appendChild(words);
      paragraph.dataset.ref = section.ref.join(".");
      readerText.appendChild(paragraph);
      // A section is the second number of its ref (chapter, section); comments name it too.
      var key = section.ref.length > 1 ? String(section.ref[1]) : null;
      if (key && !readerNotes[key]) {
        readerNotes[key] = el("div", "reader-notes");
        readerText.appendChild(readerNotes[key]);
      }
    });
    var credit = el("p", "attribution", t(locale, "reader.credit", { source: data.textSource, license: data.license }));
    pageCredits(readerText).appendChild(credit);
    if (/^https:\/\//.test(data.sefariaUrl)) {
      var link = el("a", "copy", t(locale, "openInSefaria"));
      link.href = httpsUrl(data.sefariaUrl);
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      readerText.appendChild(link);
    }
    appendStudyLinks();
    showReaderTranslation(data);
    readerSteps.show(neighborNames(data, data.prev), neighborNames(data, data.next));
    readerText.setAttribute("aria-busy", "false");
    syncReaderCommentaries();
    renderReaderCommentaries();
    bookmarks.refresh();
    syncSaveUI();
  }

  function showReaderError(error) {
    readerNavigation = { prev: null, next: null };
    readerSteps.show(null, null);
    readerText.textContent = "";
    readerText.appendChild(errorNotice(error));
    readerText.setAttribute("aria-busy", "false");
  }

  function fetchUnits(book) {
    if (readerUnits[book]) return Promise.resolve(readerUnits[book]);
    return apiFetch("/api/read/units?book=" + encodeURIComponent(book))
      .then(function (r) {
        if (!r.ok) throw new Error("units " + r.status);
        return r.json();
      })
      .then(function (data) {
        readerUnits[book] = data;
        return data;
      });
  }

  // A page read lately is kept in this browser, so it opens at once with the server asleep. Few pages and
  // oldest out first: a page is a few kilobytes, and the browser's storage is small.
  // The page itself: the copy kept on this device (saved, read lately, or readied for the days ahead), else
  // (for a book's first page) the file shipped with the page (scripts/build_first_pages.py), else the
  // server. A page kept on this device opens with no connection, and a saved one with the commentaries
  // kept beside it.
  function loadReaderPageData(place, params, peek) {
    return savedGet(savedKey(place)).catch(function () { return null; }).then(function (saved) {
      if (saved && saved.data) {
        Object.keys(saved.commentaries).forEach(function (id) {
          readerCommentaryCache[id + "|" + savedKey(place)] = saved.commentaries[id];
        });
        // A copy readied ahead, or read before, counts as read now: without this it never entered the
        // recent list, and one readied ahead was later dropped with the other days that passed.
        if (!peek && !isKept(saved)) rememberRecent(place, saved.data);
        return saved.data;
      }
      return loadPageFromNetwork(place, params).then(function (data) {
        if (!peek) rememberRecent(place, data);
        return data;
      });
    });
  }

  function loadPageFromNetwork(place, params) {
    var first = ((readerUnits[place.book] || {}).units || [])[0];
    var isFirstPage = first && first.he === place.unit && first.pages[0] === place.page;
    var path = "/api/read?" + params.toString();
    var fromServer = function () {
      return apiFetch(path).then(function (r) {
        return r.json().then(function (body) {
          if (!r.ok) throw new Error(codeMessage(body) || body.error || t(locale, "error.generic"));
          return body;
        });
      });
    };
    if (!isFirstPage) return fromServer();
    return (offlineStore ? offlineStore.answer(path) : Promise.resolve(null)).then(function (saved) {
      if (saved) return fromServer(); // saved with its book: no file to wait for
      return fetch("/first-pages/" + encodeURIComponent(place.book) + ".json")
        .then(function (r) {
          if (!r.ok) throw new Error("first page " + r.status);
          return r.json();
        })
        .catch(fromServer);
    });
  }

  // Shows a page. Where the place named is not a real one, the book's first page opens.
  // `stayPut` is for the controls at the top of the reader: the page does not scroll to its start.
  // `peek` is for the guide, which only shows the page: it is not one that was read.
  function openReaderPage(position, pushHash, highlight, stayPut, peek) {
    readerHighlight = highlight || null;
    readerText.setAttribute("aria-busy", "true");
    var disarm = armWaking();
    // With no connection the list of units may be missing: a page kept on this device still opens, as asked
    // for. It does not wait for the list either: the pickers are filled in when the list arrives.
    return savedGet(savedKey(position))
      .catch(function () { return null; })
      .then(function (copy) {
        if (!(copy && copy.data) || readerUnits[position.book]) return fetchUnits(position.book).catch(function () { return null; });
        fetchUnits(position.book).then(function () {
          if (readerPosition && readerPosition.book === position.book) syncReaderPickers(readerPosition);
        }).catch(function () { /* the pickers stay as they are */ });
        return null;
      })
      .then(function () {
        if (!readerUnits[position.book]) return position;
        var unit = readerUnitInfo(position.book, position.unit) || readerUnits[position.book].units[0];
        var page = unit.pages.indexOf(position.page) === -1 ? unit.pages[0] : position.page;
        return { book: position.book, unit: unit.he, page: page };
      })
      .then(function (place) {
        if (readerUnits[place.book]) syncReaderPickers(place);
        var params = new URLSearchParams({ book: place.book, unit: place.unit, page: String(place.page) });
        return loadReaderPageData(place, params, peek)
          .then(function (data) {
            readerPosition = place;
            if (!peek) saveReaderPosition(place);
            renderReaderPage(data);
            readerHighlight = null;
            var asked = readerPositionFromHash();
            if (pushHash === false && !peek && asked && readerHash(asked) !== readerHash(place)) {
              toast(t(locale, "route.notFound"));
              history.replaceState(null, "", readerHash(place));
            }
            if (pushHash !== false && location.hash !== readerHash(place)) history.pushState(null, "", readerHash(place));
            var hit = document.getElementById("reader-hit");
            if (hit || !stayPut) (hit || readerEl).scrollIntoView({ block: hit ? "center" : "start" });
          });
      })
      .catch(function (err) { showReaderError(err); })
      .then(disarm);
  }

  // --- Saved pages: a page kept with its note and commentaries, on this device only -----------------
  //
  // A saved page is kept whole, in the browser's IndexedDB, so it opens with no connection. The pages
  // saved before that were only a place and a note (localStorage): they move across once, and fill in
  // their text the next time they are opened with a connection.

  var LEGACY_SAVED_KEY = "helech-va-ruach:saved";
  var SAVED_DB_NAME = "helech-va-ruach-saved";
  var SAVED_STORE = "pages";
  var readerSaveBtn = document.getElementById("reader-save");
  var readerDownloadBtn = document.getElementById("reader-download");
  var readerShareBtn = document.getElementById("reader-share");
  var readerSavedEl = document.getElementById("reader-saved");
  var readerSavedPanel = document.getElementById("reader-saved-panel");
  var readerDoneBtn = document.getElementById("reader-done");
  var readerDoneLabel = document.getElementById("reader-done-label");
  var savedDbPromise = null;
  var savingNow = false; // a save or un-save is in progress

  function savedDb() {
    if (savedDbPromise) return savedDbPromise;
    savedDbPromise = new Promise(function (resolve, reject) {
      if (!window.indexedDB) {
        reject(new Error("no indexedDB"));
        return;
      }
      var open = indexedDB.open(SAVED_DB_NAME, 1);
      open.onupgradeneeded = function () {
        open.result.createObjectStore(SAVED_STORE, { keyPath: "id" });
      };
      open.onsuccess = function () { resolve(open.result); };
      open.onerror = function () { reject(open.error); };
    });
    return savedDbPromise;
  }

  function savedRequest(mode, run) {
    return savedDb().then(function (db) {
      return new Promise(function (resolve, reject) {
        var transaction = db.transaction(SAVED_STORE, mode);
        var request = run(transaction.objectStore(SAVED_STORE));
        transaction.oncomplete = function () { resolve(request && request.result); };
        transaction.onerror = function () { reject(transaction.error); };
        transaction.onabort = function () { reject(transaction.error); };
      });
    });
  }

  function savedAll() {
    return savedRequest("readonly", function (store) { return store.getAll(); });
  }

  function savedGet(id) {
    return savedRequest("readonly", function (store) { return store.get(id); });
  }

  // A link taken from a saved copy, which can come from Drive: only https addresses are followed.
  function httpsUrl(url) {
    return typeof url === "string" && /^https:\/\//i.test(url) ? url : "#";
  }

  function savedPut(item) {
    return savedRequest("readwrite", function (store) { return store.put(item); }).then(function (result) {
      if (drive) drive.changed();
      return result;
    });
  }

  // A kept item the visitor removes is told to Drive as a deletion. Nothing else is: an item that is
  // only missing here (the browser dropped this site's storage) comes back from Drive.
  function driveDeleted(id) {
    if (drive) drive.markDeleted(id);
  }

  function savedDelete(id) {
    var wasKept = false;
    return savedRequest("readwrite", function (store) {
      var read = store.get(id);
      read.onsuccess = function () {
        wasKept = Boolean(read.result && read.result.kept);
        store["delete"](id);
      };
      return read;
    }).then(function (result) {
      if (wasKept) driveDeleted(id);
      if (drive) drive.changed();
      return result;
    });
  }

  function savedKey(position) {
    return [position.book, position.unit, position.page].join("|");
  }

  // The pages saved before IndexedDB, from localStorage, each entry checked: one that is not a well-formed
  // page is dropped, so damaged or foreign data cannot break the reader.
  function readLegacySaved() {
    var clean = [];
    try {
      var stored = JSON.parse(localStorage.getItem(LEGACY_SAVED_KEY));
      if (!stored || typeof stored !== "object" || Array.isArray(stored)) return clean;
      Object.keys(stored).forEach(function (key) {
        var item = stored[key];
        if (item && typeof item === "object" && typeof item.book === "string" && typeof item.unit === "string" &&
            typeof item.page === "number" && typeof item.title === "string") {
          clean.push({
            id: savedKey(item), book: item.book, unit: item.unit, page: item.page,
            title: item.title, titleEn: item.title,
            note: typeof item.note === "string" ? item.note : "",
            savedAt: Date.parse(item.at) || 0, data: null, commentaries: {},
          });
        }
      });
    } catch (err) {
      /* nothing saved that can be read */
    }
    return clean;
  }

  function migrateLegacySaved() {
    var legacy = readLegacySaved();
    if (!legacy.length) return Promise.resolve();
    return Promise.all(legacy.map(savedPut)).then(function () {
      try {
        localStorage.removeItem(LEGACY_SAVED_KEY);
      } catch (err) {
        /* the old copy stays; saving it again does no harm */
      }
    });
  }

  var RECENT_LIMIT_KEY = "helech-va-ruach:recent-limit";
  var DEFAULT_RECENT_LIMIT = 10;
  var AHEAD_LIMIT = 40; // pages readied for the days ahead

  var COUNT_MIN = 1;
  var COUNT_MAX = 500;

  // A saved count setting: a whole number from COUNT_MIN to COUNT_MAX, else the default.
  function readCount(key) {
    try {
      var chosen = Number(localStorage.getItem(key));
      return Number.isInteger(chosen) && chosen >= COUNT_MIN && chosen <= COUNT_MAX ? chosen : DEFAULT_RECENT_LIMIT;
    } catch (err) {
      return DEFAULT_RECENT_LIMIT; // private browsing: the default holds
    }
  }

  function saveCount(key, count) {
    try {
      localStorage.setItem(key, String(count));
    } catch (err) {
      /* the choice holds until the page is reloaded */
    }
  }

  var COUNT_PRESETS = [5, 10, 20, 50];

  // A count to set: tap one of the usual counts, or "other" and type a whole number into the box.
  // `choose(count)` runs only with a valid whole number; anything else is flagged and not saved.
  function mountCountSetting(field, current, choose) {
    var row = el("div", "lang-switch");
    row.setAttribute("role", "group");
    row.setAttribute("aria-label", field.getAttribute("aria-label"));
    row.dataset.i18nAriaLabel = field.dataset.i18nAriaLabel;
    field.before(row);

    function choice(label, onClick) {
      var button = el("button", "lang-btn", label);
      button.type = "button";
      button.addEventListener("click", onClick);
      row.appendChild(button);
      return button;
    }

    var presets = COUNT_PRESETS.map(function (count) {
      return choice(String(count), function () {
        field.value = String(count);
        field.setCustomValidity("");
        showChosen(false);
        choose(count);
      });
    });
    var other = choice(t(locale, "settings.countOther"), function () {
      showChosen(true);
      field.focus();
    });
    other.dataset.i18n = "settings.countOther";

    function showChosen(typed) {
      typed = typed || presets.every(function (button) { return button.textContent !== field.value; });
      presets.concat(other).forEach(function (button) {
        var chosen = button === other ? typed : !typed && button.textContent === field.value;
        button.classList.toggle("active", chosen);
        button.setAttribute("aria-pressed", chosen ? "true" : "false");
      });
      field.hidden = !typed;
    }

    field.value = String(current);
    showChosen(false);
    field.addEventListener("change", function () {
      var count = Number(field.value);
      var valid = field.value !== "" && Number.isInteger(count) && count >= COUNT_MIN && count <= COUNT_MAX;
      field.setCustomValidity(valid ? "" : t(locale, "settings.countCustomLabel"));
      if (valid) choose(count);
      else field.reportValidity();
    });
  }

  // How many of the pages read lately are kept (and listed under "נקראו לאחרונה"); a page the visitor
  // saved is never counted or dropped.
  function recentLimit() {
    return readCount(RECENT_LIMIT_KEY);
  }

  // A page saved before pages read lately were kept has no `kept` field, and counts as saved.
  function isKept(item) {
    return item.kept !== false;
  }

  // Forgets the oldest of the pages merely read lately, past the limit.
  function pruneRecent() {
    return savedAll().then(function (items) {
      // Pages and searches each keep their own number of recent ones.
      var doomed = [];
      [false, true].forEach(function (searches) {
        var recent = items.filter(function (item) {
          return (item.kind === "search") === searches && !isKept(item) && !item.ahead;
        });
        recent.sort(function (a, b) { return b.savedAt - a.savedAt; });
        doomed = doomed.concat(recent.slice(recentLimit()));
      });
      return Promise.all(doomed.map(function (item) { return savedDelete(item.id); }));
    });
  }

  function recentItem(place, data) {
    return {
      id: savedKey(place), book: place.book, unit: place.unit, page: place.page,
      title: data.citation, titleEn: data.citationEn, kept: false, savedAt: Date.now(),
      data: data, commentaries: {},
    };
  }

  // The page just read is remembered, so it opens again with no connection. A page saved keeps its
  // state, its date and its commentaries; one readied for the days ahead becomes an ordinary recent page.
  function rememberRecent(place, data) {
    savedRequest("readwrite", function (store) {
      var read = store.get(savedKey(place));
      read.onsuccess = function () {
        var existing = read.result;
        store.put(existing && isKept(existing)
          ? Object.assign({}, existing, { data: data })
          : Object.assign(recentItem(place, data), { commentaries: (existing && existing.commentaries) || {} }));
      };
      return read;
    }).then(pruneRecent).then(renderSavedList).then(function () {
      if (drive) drive.changed();
    }).catch(function () { /* nothing is remembered; reading is unaffected */ });
  }

  // A page readied for the days ahead (`ahead`) is kept only if the visitor has no copy of it; reading it
  // makes it an ordinary recent page (see rememberRecent). It is not listed and not counted by the limit.
  function keepAhead(place, data) {
    return savedRequest("readwrite", function (store) {
      var read = store.get(savedKey(place));
      read.onsuccess = function () {
        if (!read.result) store.put(Object.assign(recentItem(place, data), { ahead: true }));
      };
      return read;
    });
  }

  function dropStaleAhead(wantedKeys) {
    return savedAll().then(function (items) {
      return Promise.all(items
        .filter(function (item) { return item.ahead && wantedKeys.indexOf(item.id) === -1; })
        .map(function (item) { return savedDelete(item.id); }));
    });
  }

  mountCountSetting(document.getElementById("recent-limit"), recentLimit(), function (count) {
    saveCount(RECENT_LIMIT_KEY, count);
    pruneRecent().then(syncSaveUI).catch(function () { /* nothing to forget */ });
  });

  // Asks the browser once to keep this site's data (saved pages, learned days) rather than clear it
  // when the device is short of space.
  function askToKeepStorage() {
    try {
      if (navigator.storage && navigator.storage.persist && !localStorage.getItem("helech-va-ruach:persist-asked")) {
        localStorage.setItem("helech-va-ruach:persist-asked", "1");
        navigator.storage.persist().catch(function () { /* the data is kept as usual */ });
      }
    } catch (err) {
      /* nothing to ask */
    }
  }

  // An icon button has no text of its own: its label is for screen readers and a tooltip.
  function setToolLabel(button, key) {
    var label = t(locale, key);
    button.setAttribute("aria-label", label);
    button.title = label;
  }

  // The saved pages, then the ones read lately, in a panel under the list icon, newest first; the count
  // on the icon is of the saved ones.
  // Only the newest rows of a list show; the rest wait behind a button, so a long list stays short.
  var LIST_SHOWN_KEY = RECENT_LIMIT_KEY.replace("recent-limit", "list-shown");

  // How many rows a list shows when it opens, and how many each "show more" adds; set in the settings.
  function savedShown() {
    return readCount(LIST_SHOWN_KEY);
  }
  var savedExpanded = {}; // list key -> rows showing, once the reader asked for more

  function appendLimited(panel, rows, key, rerender) {
    var step = savedShown();
    var visible = Math.max(savedExpanded[key] || 0, step);
    rows.slice(0, visible).forEach(function (row) { panel.appendChild(row); });
    if (rows.length <= step) return;
    var remaining = rows.length - visible;
    var more = el("button", "copy saved-more", t(locale, remaining > 0 ? "reader.savedMore" : "reader.savedLess", { n: Math.min(step, remaining) }));
    more.type = "button";
    more.setAttribute("aria-expanded", remaining > 0 ? "false" : "true");
    more.addEventListener("click", function () {
      savedExpanded[key] = remaining > 0 ? visible + step : 0;
      rerender();
    });
    panel.appendChild(more);
  }

  mountCountSetting(document.getElementById("list-shown"), savedShown(), function (count) {
    saveCount(LIST_SHOWN_KEY, count);
    savedExpanded = {};
    renderSavedList();
  });

  // Drive content is untrusted: a saved item that came from there is checked and rebuilt from the
  // fields this app reads, so nothing else in it is ever used.
  function validSyncedItem(item) {
    var bad = function () { throw new Error("not a saved item"); };
    if (!item || typeof item !== "object" || typeof item.id !== "string" || item.id.length > 4000) bad();
    if (typeof item.title !== "string" || !item.data || typeof item.data !== "object") bad();
    var titleEn = typeof item.titleEn === "string" ? item.titleEn : item.title;
    if (item.kind === "search") {
      if (typeof item.query !== "string") bad();
      return {
        id: item.id, kind: "search", kept: true, savedAt: 0, title: item.title, titleEn: titleEn, query: item.query,
        data: item.data, snapshot: item.snapshot, answer: item.answer && typeof item.answer === "object" ? item.answer : null,
      };
    }
    if (item.kind === "chat") return validSyncedChat(item, bad);
    if (item.kind === "notes") return validSyncedNotes(item, bad);
    if (item.kind !== undefined || typeof item.book !== "string" || typeof item.unit !== "string" || (typeof item.page !== "string" && !isFinite(item.page))) bad();
    return {
      id: item.id, book: item.book, unit: item.unit, page: item.page, kept: true, savedAt: 0,
      title: item.title, titleEn: titleEn, data: item.data,
      commentaries: item.commentaries && typeof item.commentaries === "object" ? item.commentaries : {},
    };
  }

  // A page's notes travel through Drive as one item each (`notes|<page key>`), so they outlive this
  // browser's storage. What comes from Drive is untrusted: only the fields the notes use are taken.
  var NOTES_SYNC_PREFIX = "notes|";

  function noteItemsForSync() {
    var notes = readNotes();
    return Object.keys(notes).map(function (key) {
      var record = notes[key];
      return { id: NOTES_SYNC_PREFIX + key, kind: "notes", kept: true, savedAt: record.at || 0, title: record.title || key, data: record };
    });
  }

  function putSyncedNotes(item) {
    var notes = readNotes();
    notes[item.data.key] = Object.assign({}, item.data, { at: item.savedAt });
    return writeNotes(notes) ? Promise.resolve() : Promise.reject(new Error("notes not written"));
  }

  function removeSyncedNotes(id) {
    var notes = readNotes();
    delete notes[id.slice(NOTES_SYNC_PREFIX.length)];
    writeNotes(notes);
    return Promise.resolve();
  }

  function validSyncedNotes(item, bad) {
    var data = item.data;
    if (item.id.indexOf(NOTES_SYNC_PREFIX) !== 0 || data.key !== item.id.slice(NOTES_SYNC_PREFIX.length)) bad();
    if (!Array.isArray(data.items) || !data.items.length || data.items.length > 100) bad();
    var items = data.items.map(function (note) {
      if (!note || typeof note.text !== "string" || !note.text) bad();
      var clean = { text: note.text.slice(0, 2000), at: Number.isFinite(note.at) ? note.at : 0 };
      if (Number.isInteger(note.part) && note.part >= 0 && typeof note.label === "string") {
        clean.part = note.part;
        clean.label = note.label.slice(0, 200);
      }
      return clean;
    });
    var position = {};
    if (data.position && typeof data.position === "object") {
      Object.keys(data.position).slice(0, 6).forEach(function (name) {
        var value = data.position[name];
        if ((typeof value === "string" && value.length <= 100) || Number.isFinite(value)) position[name] = value;
      });
    }
    return {
      id: item.id, kind: "notes", kept: true, savedAt: 0, title: item.title.slice(0, 200),
      data: { key: data.key, title: item.title.slice(0, 200), position: position, items: items, at: 0 },
    };
  }

  // A kept conversation from Drive: only well-formed turns are taken, and the page and the groups of results
  // are bounded, so they are safe to send back to the prompt builder.
  function validSyncedChat(item, bad) {
    var data = item.data;
    if (!Array.isArray(data.turns) || data.turns.length > 200) bad();
    var turns = data.turns.map(function (turn) {
      if (!turn || (turn.role !== "user" && turn.role !== "assistant") || typeof turn.content !== "string") bad();
      return { role: turn.role, content: turn.content.slice(0, 20000) };
    });
    var page = data.page && typeof data.page.citation === "string" && typeof data.page.text === "string"
      ? { citation: data.page.citation.slice(0, 200), text: data.page.text.slice(0, 19000) }
      : null;
    return {
      id: item.id, kind: "chat", kept: true, savedAt: 0, title: item.title.slice(0, 200),
      data: {
        turns: turns, page: page,
        groups: Array.isArray(data.groups) ? data.groups.slice(0, 5) : null,
        selection: typeof data.selection === "string" ? data.selection.slice(0, 3900) : "",
      },
    };
  }

  var drive = null;
  var driveSectionEl = document.getElementById("drive-section");
  var driveStatusEl = document.getElementById("drive-status");
  var driveButtons = {
    connect: document.getElementById("drive-connect"),
    sync: document.getElementById("drive-sync"),
    disconnect: document.getElementById("drive-disconnect"),
  };

  function renderDrive(state) {
    var key = "drive.status" + state.phase.charAt(0).toUpperCase() + state.phase.slice(1);
    if (state.phase === "error") key = state.detail === "network" ? "drive.statusNetwork" : "drive.statusError";
    var text = t(locale, key, { time: new Date(state.at).toLocaleString(locale, { dateStyle: "short", timeStyle: "short" }) });
    var chip = document.getElementById("sync-chip");
    document.getElementById("sync-renew").hidden = state.phase !== "needsSignIn";
    chip.dataset.phase = state.phase;
    chip.setAttribute("aria-label", text);
    chip.title = text;
    if (!driveStatusEl) return;
    if (state.skipped) text += " " + t(locale, "drive.statusSkipped", { n: state.skipped });
    driveStatusEl.textContent = text;
    var connected = state.phase !== "signedOut" && state.phase !== "off";
    driveButtons.connect.hidden = state.phase !== "signedOut" && state.phase !== "needsSignIn";
    driveButtons.connect.textContent = t(locale, state.phase === "needsSignIn" ? "drive.reconnect" : "drive.connect");
    driveButtons.sync.hidden = !(state.phase === "synced" || state.phase === "syncing" || state.phase === "error");
    driveButtons.sync.disabled = state.phase === "syncing";
    driveButtons.disconnect.hidden = !connected;
  }

  var googleAskedAt = 0; // when Google's sign-in window was last about to open

  drive = window.DriveSync.create({
    clientId: window.GOOGLE_CLIENT_ID || "",
    prefix: "helech-va-ruach",
    marks: { done: "helech-va-ruach:learned-pages", times: "helech-va-ruach:done-times", days: "helech-va-ruach:learned", bookmarks: "helech-va-ruach:bookmarks", places: "helech-va-ruach:places" },
    store: {
      listKept: function () {
        return savedAll().then(function (items) {
          return items.filter(function (item) { return item.kept === true && !item.ahead && (item.kind === undefined || item.kind === "search" || item.kind === "chat"); }).concat(noteItemsForSync());
        });
      },
      put: function (item) {
        return item.kind === "notes" ? putSyncedNotes(item) : savedRequest("readwrite", function (store) { return store.put(item); });
      },
      remove: function (id) {
        return id.indexOf(NOTES_SYNC_PREFIX) === 0 ? removeSyncedNotes(id) : savedRequest("readwrite", function (store) { return store["delete"](id); });
      },
    },
    validate: validSyncedItem,
    recents: {
      own: function () {
        return savedAll().then(function (items) { return { entries: ownRecentEntries(items), hidden: recentHidden() }; });
      },
      receive: receiveRecents,
    },
    onRenewing: function () {
      googleAskedAt = Date.now();
      toast(t(locale, drive.state().phase === "signedOut" ? "drive.connecting" : "drive.renewing"), 3500);
    },
    onPulled: function () {
      syncDoneButton();
      syncNoteBox();
      renderSavedList();
      if (typeof renderSearchSavedList === "function") renderSearchSavedList();
      bookmarks.refresh();
    },
  });
  if (drive.configured) {
    driveSectionEl.hidden = false;
    document.getElementById("sync-chip").hidden = false;
    var syncChip = document.getElementById("sync-chip");
    // Google's script is fetched only when a visitor reaches for the sign-in, never on page load.
    syncChip.addEventListener("pointerdown", function () {
      var phase = drive.state().phase;
      if (phase === "signedOut" || phase === "needsSignIn") drive.preload();
    });
    // Signed in before and run out: the tap signs in again. Failed: it tries again. Otherwise it opens the
    // sync settings, which say what connecting does before Google's window opens.
    syncChip.addEventListener("click", function () {
      var phase = drive.state().phase;
      if (phase === "needsSignIn") {
        drive.preload().then(function () { return drive.connect(); });
      } else if (phase === "error") {
        drive.syncNow();
      } else {
        openAiSettings();
        driveSectionEl.scrollIntoView({ block: "start" });
      }
    });
    document.getElementById("sync-renew").addEventListener("click", function () {
      drive.preload().then(function () { return drive.connect(); });
    });
    drive.onStatus(renderDrive);
    renderDrive(drive.state());
    driveButtons.connect.addEventListener("click", function () { drive.connect(); });
    driveButtons.sync.addEventListener("click", function () { drive.syncNow(); });
    driveButtons.disconnect.addEventListener("click", function () { drive.disconnect(); });
    // Any tap renews a sign-in that has run out or is about to, but not in the middle of the guide; the sync
    // controls handle their own taps.
    document.addEventListener("click", function (event) {
      if (!event.target.closest("#sync-chip, #drive-section, #settings-guide, .guide-dialog, .guide-overlay")) drive.renewOnGesture();
    }, true);
    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState === "visible") drive.refreshIfStale();
    });
    drive.resume();
  }

  // --- The recent list across devices --------------------------------------
  //
  // What was read recently also travels through Drive (see drive-sync.js), as titles and places only.
  // The entries from other devices are kept here, apart from the pages on this device, and shown beside
  // them; one opens from the server, like a page not read before. A recent entry removed here is hidden
  // by its id and time, so the other devices drop it too, unless it is read again later.
  var RECENT_REMOTE_KEY = "helech-va-ruach:recent-remote";
  var RECENT_HIDDEN_KEY = "helech-va-ruach:recent-hidden";
  var RECENT_KEPT_MAX = 100;

  function readStoredObject(key, fallback) {
    try {
      var value = JSON.parse(localStorage.getItem(key) || "null");
      return value && typeof value === "object" ? value : fallback;
    } catch (err) {
      return fallback;
    }
  }

  function writeStoredObject(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch (err) { /* the list just stays as it was */ }
  }

  function recentHidden() { return readStoredObject(RECENT_HIDDEN_KEY, {}); }

  function hideRecent(id) {
    var hidden = recentHidden();
    hidden[id] = Date.now();
    var newest = Object.keys(hidden).sort(function (a, b) { return hidden[b] - hidden[a]; }).slice(0, 200);
    var kept = {};
    newest.forEach(function (key) { kept[key] = hidden[key]; });
    writeStoredObject(RECENT_HIDDEN_KEY, kept);
    if (drive) drive.changed();
  }

  function remoteRecents() {
    var list = readStoredObject(RECENT_REMOTE_KEY, []);
    return Array.isArray(list) ? list : [];
  }

  function dropRemoteRecent(id) {
    writeStoredObject(RECENT_REMOTE_KEY, remoteRecents().filter(function (entry) { return entry.id !== id; }));
  }

  function forgetRecent(item) {
    if (item.remote) {
      dropRemoteRecent(item.id);
      hideRecent(item.id);
      return Promise.resolve();
    }
    return savedDelete(item.id).then(function () {
      if (isKept(item)) return;
      dropRemoteRecent(item.id);
      hideRecent(item.id);
    });
  }

  // A page or search from another device, as far as it can be trusted: nothing else is taken.
  function cleanRemoteRecent(entry) {
    var base = { id: entry.id, kind: entry.kind, title: entry.title.slice(0, 300), at: entry.at };
    if (typeof entry.titleEn === "string") base.titleEn = entry.titleEn.slice(0, 300);
    if (entry.kind === "search") {
      if (typeof entry.query !== "string" || !entry.query.trim() || entry.query.length > 400) return null;
      base.query = entry.query;
      return base;
    }
    var place = entry.position;
    if (entry.kind !== "page" || !place || typeof place.book !== "string" || place.book.length > 100) return null;
    if (typeof place.unit !== "string" || place.unit.length > 200 || !Number.isInteger(place.page) || place.page < 1 || place.page > 5000) return null;
    base.position = { book: place.book, unit: place.unit, page: place.page };
    return base;
  }

  function ownRecentEntries(items) {
    return items.filter(function (item) {
      return !isKept(item) && !item.ahead && item.kind !== "chat" && (item.kind === "search" || item.book);
    }).map(function (item) {
      var entry = { id: item.id, kind: item.kind === "search" ? "search" : "page", title: item.title, titleEn: item.titleEn, at: item.savedAt };
      if (item.kind === "search") entry.query = item.query;
      else entry.position = { book: item.book, unit: item.unit, page: item.page };
      return entry;
    });
  }

  // From drive-sync: the other devices' entries and what they hid. Returns whether the list changed.
  function receiveRecents(received) {
    var hiddenHere = recentHidden();
    var entries = received.entries.filter(function (entry) {
      var hiddenAt = Math.max(hiddenHere[entry.id] || 0, received.hidden[entry.id] || 0);
      return entry.at > hiddenAt;
    }).map(cleanRemoteRecent).filter(Boolean);
    entries.sort(function (a, b) { return b.at - a.at; });
    entries = entries.slice(0, RECENT_KEPT_MAX);
    var before = JSON.stringify(remoteRecents());
    writeStoredObject(RECENT_REMOTE_KEY, entries);
    return JSON.stringify(entries) !== before;
  }

  // The device's items, and the other devices' entries not read here, together at most as many recent ones
  // as the chosen limit. An entry also kept or read on this device shows once, from here.
  function withRemoteRecents(items, searches) {
    var present = {};
    items.forEach(function (item) { present[item.id] = true; });
    var remote = remoteRecents().filter(function (entry) {
      return (entry.kind === "search") === searches && !present[entry.id];
    }).map(function (entry) {
      var item = { id: entry.id, kept: false, remote: true, title: entry.title, titleEn: entry.titleEn || entry.title, savedAt: entry.at, query: entry.query };
      if (entry.kind === "search") item.kind = "search";
      else Object.assign(item, entry.position);
      return item;
    });
    var recent = items.filter(function (item) { return !isKept(item); }).concat(remote);
    recent.sort(function (a, b) { return b.savedAt - a.savedAt; });
    var dropped = {};
    recent.slice(recentLimit()).forEach(function (item) { dropped[item.id] = true; });
    return items.concat(remote).filter(function (item) { return !dropped[item.id]; });
  }

  function renderSavedList() {
    savedAll().then(function (items) {
      items = withRemoteRecents(items.filter(function (item) { return !item.ahead && item.kind !== "search" && item.kind !== "chat"; }), false);
      var saved = items.filter(isKept);
      setToolLabel(readerSavedEl.querySelector("summary"), "reader.savedList");
      readerSavedPanel.textContent = "";
      [["reader.savedHeading", saved], ["reader.recentHeading", items.filter(function (item) { return !isKept(item); })]]
        .forEach(function (group) {
          if (!group[1].length) return;
          readerSavedPanel.appendChild(el("p", "reader-saved-heading", t(locale, group[0])));
          var rows = group[1].sort(function (a, b) { return b.savedAt - a.savedAt; }).map(savedRow);
          appendLimited(readerSavedPanel, rows, group[0], renderSavedList);
        });
      if (!items.length) readerSavedPanel.appendChild(el("p", "reader-saved-heading", t(locale, "reader.noSaved")));
      appendNotesToSavedPanel(readerSavedPanel);
    }).catch(function () { /* the list stays as it was */ });
  }

  function savedRow(item) {
    var row = el("div", "reader-saved-row");
    var open = hebrewSpan("button", "reader-saved-open", locale === "he" ? item.title : item.titleEn);
    open.type = "button";
    open.addEventListener("click", function () {
      readerSavedEl.open = false;
      bookmarks.arrive(true);
      openReaderPage({ book: item.book, unit: item.unit, page: item.page }, true);
    });
    var remove = el("button", "reader-saved-remove", "✕");
    remove.type = "button";
    remove.setAttribute("aria-label", t(locale, "reader.delete"));
    remove.addEventListener("click", function () {
      forgetRecent(item).then(syncSaveUI).catch(function () {
        remove.textContent = "!"; // the row is still there: the delete did not happen
      });
    });
    row.appendChild(open);
    row.appendChild(remove);
    return row;
  }

  function syncSaveUI() {
    readerDownloadBtn.disabled = !readerData;
    readerShareBtn.disabled = !readerData;
    setToolLabel(readerDownloadBtn, "reader.download");
    syncDoneButton();
    syncNoteBox();
    savedDb().then(function () {
      readerSaveBtn.hidden = false;
      readerSavedEl.hidden = false;
      readerSaveBtn.disabled = !readerPosition;
      readerSaveBtn.setAttribute("aria-label", t(locale, "reader.save"));
      return readerPosition ? savedGet(savedKey(readerPosition)) : null;
    }).then(function (item) {
      var saved = !!item && isKept(item);
      readerSaveBtn.setAttribute("aria-pressed", saved ? "true" : "false");
      readerSaveBtn.title = t(locale, saved ? "reader.saved" : "reader.save");
      renderSavedList();
      renderSearchSavedList();
      syncSearchSaveButton();
    }).catch(function () {
      // No IndexedDB (a private window, say): downloading and marking still work, saving does not.
      readerSaveBtn.hidden = true;
      readerSavedEl.hidden = true;
      searchSaveBtn.hidden = true;
      searchSavedEl.hidden = true;
    });
  }

  // --- Marking a page learned: kept on the device, and synced by Drive when connected ----------------

  var LEARNED_PAGES_KEY = "helech-va-ruach:learned-pages";

  function readLearnedPages() {
    try {
      var stored = JSON.parse(localStorage.getItem(LEARNED_PAGES_KEY));
      return stored && typeof stored === "object" && !Array.isArray(stored) ? stored : {};
    } catch (err) {
      return {};
    }
  }

  // How many times a page was learned: a map key -> count for 2 or more, kept next to the done mark; a
  // page that is done and has no count was learned once.
  var DONE_TIMES_KEY = "helech-va-ruach:done-times";
  var MAX_DONE_TIMES = 99;
  var DONE_SHADES = 5; // styles.css has a shade of the button for each
  var readerTimesEl = document.getElementById("reader-done-times");
  var readerTimesLabel = document.getElementById("reader-times-label");
  var readerTimesMinus = document.getElementById("reader-times-minus");
  var readerTimesPlus = document.getElementById("reader-times-plus");
  // The same controls again below the text, for marking the page at the end of the study.
  var readerDoneBottom = document.getElementById("reader-done-bottom");
  var readerDoneLabelBottom = document.getElementById("reader-done-label-bottom");
  var readerTimesBottom = {
    box: document.getElementById("reader-done-times-bottom"),
    label: document.getElementById("reader-times-label-bottom"),
    minus: document.getElementById("reader-times-minus-bottom"),
    plus: document.getElementById("reader-times-plus-bottom"),
  };

  function readDoneTimes() {
    try {
      var stored = JSON.parse(localStorage.getItem(DONE_TIMES_KEY));
      return stored && typeof stored === "object" && !Array.isArray(stored) ? stored : {};
    } catch (err) {
      return {};
    }
  }

  function writeDoneTimes(times) {
    try {
      localStorage.setItem(DONE_TIMES_KEY, JSON.stringify(times));
      if (drive) drive.changed();
      return true;
    } catch (err) {
      return false;
    }
  }

  // Marking a page learned again starts from once, whatever an earlier mark left behind.
  function forgetDoneTimes(key) {
    var times = readDoneTimes();
    if (times[key] === undefined) return;
    delete times[key];
    writeDoneTimes(times);
  }

  function doneTimesOf(key) {
    var count = readDoneTimes()[key];
    return Number.isInteger(count) && count > 1 ? Math.min(count, MAX_DONE_TIMES) : 1;
  }

  function adjustDoneTimes(step) {
    if (!readerPosition || !readLearnedPages()[savedKey(readerPosition)]) return;
    var key = savedKey(readerPosition);
    var next = Math.max(1, Math.min(MAX_DONE_TIMES, doneTimesOf(key) + step));
    var times = readDoneTimes();
    if (next === 1) delete times[key]; else times[key] = next;
    if (!writeDoneTimes(times)) toast(t(locale, "reader.saveFailed"));
    syncDoneButton();
  }

  readerTimesMinus.addEventListener("click", function () { adjustDoneTimes(-1); });
  readerTimesPlus.addEventListener("click", function () { adjustDoneTimes(1); });
  readerTimesBottom.minus.addEventListener("click", function () { adjustDoneTimes(-1); });
  readerTimesBottom.plus.addEventListener("click", function () { adjustDoneTimes(1); });

  // "Learned 3 times", with the number in the shade of the button.
  function showDoneTimes(label, count, shade) {
    if (count === 1) {
      label.textContent = t(locale, "reader.doneOnce");
      return;
    }
    var words = t(locale, "reader.doneTimes", { n: "|" }).split("|");
    var number = el("span", "done-count", String(count));
    number.dataset.times = shade;
    label.textContent = "";
    label.append(words[0], number, words[1]);
  }

  function drawDoneTimes(count) {
    var shade = String(Math.min(count, DONE_SHADES));
    [readerDoneBtn, readerDoneBottom].forEach(function (button) { button.dataset.times = shade; });
    [readerTimesLabel, readerTimesBottom.label].forEach(function (label) { showDoneTimes(label, count, shade); });
    readerTimesMinus.disabled = readerTimesBottom.minus.disabled = count <= 1;
    readerTimesPlus.disabled = readerTimesBottom.plus.disabled = count >= MAX_DONE_TIMES;
  }

  function syncDoneTimes(learned) {
    readerTimesEl.hidden = !learned;
    readerTimesBottom.box.hidden = !learned;
    [readerDoneBtn, readerDoneBottom].forEach(function (button) { delete button.dataset.times; });
    if (learned) drawDoneTimes(doneTimesOf(savedKey(readerPosition)));
  }

  // The day on screen, opened from the calendar, when it is only part of a siman: the "learned" button is
  // then the day's, and the siman is left alone. Null for any other page. The Rambam goes by whole chapters.
  function partialStudyDay() {
    var shown = readerDay && readerPosition && readerDay.days[readerDay.showing];
    if (!shown || /^rambam/.test(readerDay.cycle) || shown.keys.indexOf(savedKey(readerPosition)) === -1) return null;
    return { cycle: readerDay.cycle, date: shown.date };
  }

  function syncDoneButton() {
    refreshPositionNote();
    var part = partialStudyDay();
    var learned = part ? isLearned(part.cycle, part.date) : readerPosition ? Boolean(readLearnedPages()[savedKey(readerPosition)]) : false;
    readerDoneBtn.disabled = readerDoneBottom.disabled = !readerPosition;
    [readerDoneBtn, readerDoneBottom].forEach(function (button) { button.setAttribute("aria-pressed", String(learned)); });
    readerDoneLabel.textContent = readerDoneLabelBottom.textContent = t(locale, learned ? "reader.doneMarked" : "reader.done");
    syncDoneTimes(learned && !part); // the count is the siman's
    syncReaderDayButton();
  }

  function toggleLearnedPage() {
    if (!readerPosition) return;
    var part = partialStudyDay();
    if (part) {
      if (setLearned(part.cycle, part.date, !isLearned(part.cycle, part.date))) askToKeepStorage();
      else toast(t(locale, "reader.saveFailed"));
      syncDoneButton();
      return;
    }
    var all = readLearnedPages();
    var key = savedKey(readerPosition);
    if (all[key]) {
      delete all[key];
    } else {
      all[key] = new Date().toISOString();
    }
    forgetDoneTimes(key);
    try {
      localStorage.setItem(LEARNED_PAGES_KEY, JSON.stringify(all));
      if (drive) drive.changed();
      askToKeepStorage();
    } catch (err) {
      toast(t(locale, "reader.saveFailed"));
    }
    // A page of the day opened from the calendar: the day is learned once all its pages are.
    if (dailyOpened && dailyOpened.keys.indexOf(key) !== -1) {
      setLearned(dailyOpened.cycle, dailyOpened.date, dailyOpened.keys.every(function (page) { return all[page]; }));
    }
    syncDoneButton();
  }

  readerDoneBtn.addEventListener("click", toggleLearnedPage);
  readerDoneBottom.addEventListener("click", toggleLearnedPage);

  // --- Downloading the page on screen --------------------------------------------------------------

  var DOWNLOAD_FALLBACK_CSS =
    "body{font-family:serif;max-width:46rem;margin:1rem auto;padding:0 1rem;line-height:1.9}" +
    ".reader-segment{margin:0 0 .6rem}";

  function downloadFile(name, html) {
    var link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([html], { type: "text/html;charset=utf-8" }));
    link.download = name;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(function () { URL.revokeObjectURL(link.href); }, 10000);
  }

  // The page as the visitor sees it (commentaries included) in one self-contained .html file, styled
  // with the app's own stylesheet.
  function downloadReaderPage() {
    if (!readerData) return;
    var title = locale === "he" ? readerData.citation : readerData.citationEn;
    // An English name: a Hebrew file name is lost in some browsers' downloads.
    var fileName = readerData.citationEn.replace(/[^A-Za-z0-9]+/g, "_").replace(/^_|_$/g, "") + ".html";
    fetch("/styles.css").then(function (response) {
      if (!response.ok) throw new Error("css " + response.status);
      return response.text();
    }).catch(function () { return DOWNLOAD_FALLBACK_CSS; }).then(function (css) {
      var doc = document.implementation.createHTMLDocument(title);
      doc.documentElement.lang = locale;
      doc.documentElement.dir = DIR[locale];
      doc.head.appendChild(doc.createElement("meta")).setAttribute("charset", "utf-8");
      doc.head.appendChild(doc.createElement("style")).textContent = css;
      var page = readerText.cloneNode(true);
      page.removeAttribute("id");
      var card = doc.createElement("div");
      card.className = "reader-card";
      var heading = doc.createElement("h2");
      heading.className = "reader-citation";
      heading.textContent = title;
      card.appendChild(heading);
      card.appendChild(page);
      doc.body.appendChild(card);
      downloadFile(fileName, "<!doctype html>\n" + doc.documentElement.outerHTML);
    }).catch(function () {
      toast(t(locale, "reader.downloadFailed"));
    });
  }

  readerDownloadBtn.addEventListener("click", downloadReaderPage);
  searchShareBtn.addEventListener("click", function () {
    if (lastSearchQuery) shareLink(pageUrl("#q=" + encodeURIComponent(lastSearchQuery)), lastSearchQuery);
  });
  // --- Copy and share the text being read -------------------------------------------------------
  // A tap on a passage offers copy and share for it; the share button also offers the whole page;
  // text the visitor selects gets a bar at the bottom. Every copy ends with where it is from.
  var READER_UNIT = ".reader-segment";
  var READER_BAR_HIDE_MS = 600; // a tap on the bar clears the selection first; the bar outlives it for this long
  var readerSelectionText = "";
  var readerBarTimer = null;

  function readerCitationText() {
    return readerCitation.textContent;
  }

  function withSource(text, source) {
    return text + "\n\n— " + source;
  }

  function readerCopyUnits() {
    return Array.prototype.slice.call(readerText.querySelectorAll(READER_UNIT));
  }

  // Where the visitor stopped, a line of the page: remembered, or chosen by its number (static/bookmarks.js).
  // A mark is kept per part of a book ("book|part"); its place is "page:section".
  function bookmarkPlace(unit) {
    if (!readerData || !unit) return null;
    return { id: readerData.book.id + "|" + readerData.unit.he, place: readerData.page + ":" + unit.dataset.ref };
  }

  function bookmarkTitle(mark) {
    var part = mark.id.slice(mark.id.indexOf("|") + 1);
    var info = readerUnitInfo(mark.id.split("|")[0], part);
    var numbers = mark.place.split(":")[1].split(".").map(Number);
    return (locale === "he" ? part : (info && info.en) || part) + " " +
      (locale === "he" ? numbers.map(hebrewNumeral).join(", ") : numbers.join(":"));
  }

  function openBookmark(mark) {
    bookmarks.arrive(true, mark.place);
    var split = mark.id.indexOf("|");
    openReader({ book: mark.id.slice(0, split), unit: mark.id.slice(split + 1), page: Number(mark.place.split(":")[0]) }, true);
  }

  // Opens the page read last on any of the visitor's devices, when it is not the one this device has.
  function openBookmarkFromAfar() {
    var mark = bookmarks.latest();
    var position = loadReaderPosition();
    if (!mark || (position && mark.id + "|" + Bookmarks.pageOf(mark.place) === position.book + "|" + position.unit + "|" + position.page)) return false;
    openBookmark(mark);
    return true;
  }

  var BOOKMARKS_KEY = "helech-va-ruach:bookmarks";
  var bookmarks = Bookmarks.create({
    storage: function () { return localStorage; },
    placesKey: "helech-va-ruach:places",
    marksKey: BOOKMARKS_KEY,
    now: Date.now,
    page: readerText,
    unitSelector: READER_UNIT,
    list: document.getElementById("bookmarks"),
    text: function (name, vars) { return t(locale, name, vars); },
    title: bookmarkTitle,
    placeOf: bookmarkPlace,
    open: openBookmark,
    sync: function () { if (drive) drive.changed(); },
    marked: function () { toast(t(locale, "bookmark.saved")); },
    failed: function () { toast(t(locale, "reader.saveFailed")); },
  });
  bookmarks.refresh();

  // The buttons above the text, gathered in one menu (static/reader-menu.js).
  var readerMenu = ReaderMenu.create({
    storage: function () { return localStorage; },
    key: "helech-va-ruach:reader-buttons",
    reader: readerEl,
    menu: document.getElementById("reader-more"),
    panel: document.getElementById("reader-more-panel"),
    arrow: document.getElementById("reader-arrow"),
    setting: document.getElementById("show-reader-buttons"),
    title: document.getElementById("reader-citation"),
    entries: [
      { button: document.getElementById("reader-save"), label: "reader.save" },
      { button: document.getElementById("reader-share"), label: "reader.share" },
      { button: document.getElementById("reader-note-summary"), label: "reader.noteLabel", sign: "✎" },
      { button: document.getElementById("reader-ai-toggle"), label: "reader.aiToggle", sign: "✦" },
      { button: document.getElementById("reader-download"), label: "reader.download" },
      { button: document.getElementById("reader-offline"), label: "offline.readerButton" },
      { button: readerSavedEl.querySelector("summary"), label: "reader.savedList" },
    ],
    text: function (key) { return t(locale, key); },
  });

  function closeReaderCopyRow() {
    Array.prototype.forEach.call(document.querySelectorAll(".copy-row"), function (row) {
      if (row.previousElementSibling) row.previousElementSibling.classList.remove("copy-row-anchor");
      row.remove();
    });
  }

  // The icons of the row of actions, by the label they stand beside: one path each, drawn in a 24x24 box.
  var COPY_ICON = "M9 9h11v11H9zM5 15H4V4h11v1";
  var SHARE_ICON = "M4 12v7a1 1 0 001 1h14a1 1 0 001-1v-7M12 15V3m0 0L8 7m4-4l4 4";
  var PIN_ICON = "M12 21s7-6.2 7-11.5a7 7 0 10-14 0C5 14.8 12 21 12 21z";
  var ACTION_ICONS = {
    "bookmark.set": PIN_ICON + "M12 12a2.5 2.5 0 100-5 2.5 2.5 0 000 5z",
    "bookmark.clear": PIN_ICON + "M10 7.5l4 4m0-4l-4 4",
    "reader.copySegment": COPY_ICON,
    "reader.copyPage": COPY_ICON,
    "reader.share": SHARE_ICON,
    "reader.sharePage": SHARE_ICON,
    "reader.shareLinkOption": "M10 14a4 4 0 005.7 0l3-3a4 4 0 00-5.7-5.7l-1 1M14 10a4 4 0 00-5.7 0l-3 3a4 4 0 005.7 5.7l1-1",
  };

  function actionIcon(key) {
    var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
    var path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", ACTION_ICONS[key]);
    svg.appendChild(path);
    return svg;
  }

  function openReaderCopyRow(anchor, entries) {
    closeReaderCopyRow();
    var row = el("div", "copy-row");
    entries.forEach(function (entry) {
      var button = el("button", "copy", t(locale, entry[0]));
      button.type = "button";
      button.prepend(actionIcon(entry[0]));
      button.addEventListener("click", function () {
        closeReaderCopyRow();
        entry[1]();
      });
      row.appendChild(button);
    });
    if (!anchor.classList.contains("reader-head")) anchor.classList.add("copy-row-anchor");
    anchor.after(row);
    // The row can open below the screen's edge, under a long line: bring its buttons into view.
    row.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  readerText.addEventListener("click", function (event) {
    var unit = event.target.closest(READER_UNIT);
    if (!unit || event.target.closest("a, button, summary, details, input, textarea")) return;
    if (String(window.getSelection())) return; // the visitor is selecting text, not tapping
    if (unit.classList.contains("copy-row-anchor")) {
      closeReaderCopyRow();
      return;
    }
    openReaderCopyRow(unit, [
      bookmarks.action(unit),
      ["reader.copySegment", function () { copyText(withSource(unit.textContent.trim(), readerCitation.textContent)); }],
      ["reader.share", function () { shareText(withSource(unit.textContent.trim(), readerCitation.textContent)); }],
    ]);
  });

  document.addEventListener("click", function (event) {
    if (!event.target.closest(".copy-row, .copy-row-anchor, #reader-share")) closeReaderCopyRow();
  });

  var readerSelectionBar = el("div", "reader-selection-bar");
  readerSelectionBar.hidden = true;
  var readerSelectionLabels = [];
  var readerSelectionLabel = el("span", "reader-selection-label");
  readerSelectionBar.appendChild(readerSelectionLabel);
  [["reader.copy", copyText], ["reader.share", shareText]].forEach(function (entry) {
    var button = el("button", "submit");
    readerSelectionLabels.push([button, entry[0]]);
    button.type = "button";
    button.addEventListener("click", function () {
      if (!readerSelectionText) return;
      entry[1](withSource(readerSelectionText, readerCitationText()));
      readerSelectionBar.hidden = true;
    });
    readerSelectionBar.appendChild(button);
  });
  readerSelectionBar.addEventListener("mousedown", function (event) { event.preventDefault(); });
  document.body.appendChild(readerSelectionBar);

  document.addEventListener("selectionchange", function () {
    var selection = window.getSelection();
    var text = selection ? selection.toString().trim() : "";
    var inside = text && selection.anchorNode && readerText.contains(selection.anchorNode);
    clearTimeout(readerBarTimer);
    if (inside) {
      readerSelectionText = text;
      readerSelectionLabel.textContent = t(locale, "reader.selected");
      readerSelectionLabels.forEach(function (entry) { entry[0].textContent = t(locale, entry[1]); });
      readerSelectionBar.hidden = false;
      return;
    }
    readerBarTimer = setTimeout(function () {
      readerSelectionBar.hidden = true;
      readerSelectionText = "";
    }, READER_BAR_HIDE_MS);
  });

  // The share button offers the address, as it always did, and the text of the whole page.
  readerShareBtn.addEventListener("click", function () {
    if (!readerPosition) return;
    var head = readerShareBtn.closest(".reader-head");
    if (head.nextElementSibling && head.nextElementSibling.classList.contains("copy-row")) {
      closeReaderCopyRow();
      return;
    }
    openReaderCopyRow(head, [
      ["reader.shareLinkOption", function () { if (readerPosition) shareLink(pageUrl(readerHash(readerPosition)), readerCitation.textContent); }],
      ["reader.copyPage", function () { copyText(withSource(readerPageText(), readerCitationText())); }],
      ["reader.sharePage", function () { shareText(withSource(readerPageText(), readerCitationText())); }],
    ]);
  });

  function readerPageText() {
    var units = readerCopyUnits();
    if (!units.length) return readerText.textContent.trim();
    return units.map(function (unit) { return unit.textContent.trim(); }).join("\n\n");
  }

  // --- Saved searches ----------------------------------------------------------------------------
  //
  // The results on screen, with the AI answer if one was asked for, can be saved, are remembered as
  // recent, and download as a file. A search is kept as the response it got, so it shows again with no
  // connection ("show more" still needs one). They share the pages' store, told apart by `kind`.

  var savingSearch = false; // a save or un-save of the results is in progress

  function searchItem(kept) {
    return {
      id: "search|" + lastSearchQuery + "|" + JSON.stringify(lastSnapshot),
      kind: "search",
      kept: kept,
      title: lastSearchQuery,
      titleEn: lastSearchQuery,
      savedAt: Date.now(),
      query: lastSearchQuery,
      data: lastSearchData,
      snapshot: lastSnapshot,
      answer: searchAnswer,
    };
  }

  // The results just shown, as a recent search; a saved one keeps its saved state and date (an AI
  // answer belongs to the results it was asked about, so a new run has none).
  function rememberRecentSearch() {
    if (!lastSearchData) return;
    var fresh = searchItem(false);
    savedRequest("readwrite", function (store) {
      var read = store.get(fresh.id);
      read.onsuccess = function () {
        var existing = read.result;
        if (existing) {
          fresh.kept = existing.kept;
          if (existing.kept) fresh.savedAt = existing.savedAt;
        }
        store.put(fresh);
      };
      return read;
    }).then(pruneRecent).then(renderSearchSavedList).then(function () {
      if (drive) drive.changed();
    }).catch(function () { /* nothing is remembered */ });
  }

  function searchRow(item) {
    var row = el("div", "reader-saved-row");
    var open = hebrewSpan("button", "reader-saved-open", item.title);
    open.type = "button";
    open.addEventListener("click", function () { return item.remote ? runSearch(item.query, true) : openSavedSearch(item); });
    var remove = el("button", "reader-saved-remove", "✕");
    remove.type = "button";
    remove.setAttribute("aria-label", t(locale, "reader.delete"));
    remove.addEventListener("click", function () {
      forgetRecent(item).then(function () {
        renderSearchSavedList();
        syncSearchSaveButton();
      }).catch(function () {
        remove.textContent = "!"; // the row is still there: the delete did not happen
      });
    });
    row.appendChild(open);
    row.appendChild(remove);
    return row;
  }

  function renderSearchSavedList() {
    savedAll().then(function (items) {
      items = withRemoteRecents(items.filter(function (item) { return item.kind === "search"; }), true);
      var saved = items.filter(isKept);
      var badge = searchSavedEl.querySelector(".badge");
      badge.textContent = String(saved.length);
      badge.hidden = saved.length === 0;
      searchSavedPanel.textContent = "";
      [["reader.savedHeading", saved], ["reader.recentHeading", items.filter(function (item) { return !isKept(item); })]]
        .forEach(function (group) {
          if (!group[1].length) return;
          searchSavedPanel.appendChild(el("p", "reader-saved-heading", t(locale, group[0])));
          var rows = group[1].sort(function (a, b) { return b.savedAt - a.savedAt; }).map(searchRow);
          appendLimited(searchSavedPanel, rows, "search." + group[0], renderSearchSavedList);
        });
      if (!items.length) searchSavedPanel.appendChild(el("p", "reader-saved-heading", t(locale, "reader.noSaved")));
    }).catch(function () { /* the list stays as it was */ });
  }

  function syncSearchSaveButton() {
    searchTitleEl.textContent = lastSearchQuery;
    searchTitleEl.hidden = !lastSearchQuery;
    searchSaveBtn.disabled = !lastSearchData;
    searchDownloadBtn.disabled = !lastSearchData;
    searchShareBtn.disabled = !lastSearchData;
    setToolLabel(searchDownloadBtn, "reader.download");
    setToolLabel(searchShareBtn, "share.link");
    setToolLabel(searchSavedEl.querySelector("summary"), "reader.savedList");
    searchSaveBtn.setAttribute("aria-label", t(locale, "reader.save"));
    if (!lastSearchData) {
      searchSaveBtn.setAttribute("aria-pressed", "false");
      searchSaveBtn.title = t(locale, "reader.save");
      return;
    }
    var id = searchItem(false).id;
    savedAll().then(function (items) {
      var saved = items.some(function (item) { return item.id === id && item.kept; });
      searchSaveBtn.setAttribute("aria-pressed", saved ? "true" : "false");
      searchSaveBtn.title = t(locale, saved ? "reader.saved" : "reader.save");
    }).catch(function () {});
  }

  // Save, or un-save, the results on screen. Whether it is saved already is read in the same
  // transaction as the write, not taken from the button, which may not have caught up.
  function toggleSavedSearch() {
    if (!lastSearchData || inFlight || savingSearch) return;
    savingSearch = true;
    var fresh = searchItem(true);
    savedRequest("readwrite", function (store) {
      var read = store.get(fresh.id);
      read.onsuccess = function () {
        fresh.kept = !(read.result && read.result.kept);
        store.put(fresh);
      };
      return read;
    }).then(pruneRecent).then(function () {
      askToKeepStorage();
      syncSearchSaveButton();
      renderSearchSavedList();
    }).catch(function () {
      toast(t(locale, "reader.saveFailed"));
    }).then(function () { savingSearch = false; });
  }

  // Show kept results from the device, whether or not there is a connection.
  function openSavedSearch(item) {
    if (inFlight) inFlight.abort();
    showView("search");
    input.value = item.query;
    autosizeInput();
    lastSearchData = item.data;
    lastSnapshot = item.snapshot;
    lastSearchQuery = item.query;
    searchAnswer = item.answer || null;
    render(item.data, item.snapshot);
    results.setAttribute("aria-busy", "false");
    // No "#q=": back, forward or a reload would run that search live and replace the saved copy.
    history.pushState(null, "", location.pathname + location.search);
    searchSavedEl.open = false;
    syncSearchSaveButton();
    syncClearButton();
    results.scrollIntoView({ block: "start" });
  }

  function downloadSearch() {
    if (!lastSearchData || inFlight) return;
    var now = new Date();
    var pad = function (n) { return (n < 10 ? "0" : "") + n; };
    var stamp = now.getFullYear() + pad(now.getMonth() + 1) + pad(now.getDate()) + "_" + pad(now.getHours()) + pad(now.getMinutes());
    var title = lastSearchQuery;
    fetch("/styles.css").then(function (response) {
      if (!response.ok) throw new Error("css " + response.status);
      return response.text();
    }).catch(function () { return DOWNLOAD_FALLBACK_CSS; }).then(function (css) {
      var doc = document.implementation.createHTMLDocument(title);
      doc.documentElement.lang = locale;
      doc.documentElement.dir = DIR[locale];
      doc.head.appendChild(doc.createElement("meta")).setAttribute("charset", "utf-8");
      doc.head.appendChild(doc.createElement("style")).textContent = css;
      var page = results.cloneNode(true);
      page.removeAttribute("id");
      page.querySelectorAll("button, input").forEach(function (control) { control.remove(); });
      page.querySelectorAll("details").forEach(function (details) { details.setAttribute("open", ""); });
      var card = doc.createElement("div");
      card.className = "reader-card";
      var heading = doc.createElement("h2");
      heading.className = "reader-citation";
      heading.textContent = title;
      card.appendChild(heading);
      card.appendChild(page);
      doc.body.appendChild(card);
      downloadFile("search_" + stamp + ".html", "<!doctype html>\n" + doc.documentElement.outerHTML);
    }).catch(function () {
      toast(t(locale, "reader.downloadFailed"));
    });
  }

  searchSaveBtn.addEventListener("click", toggleSavedSearch);
  searchDownloadBtn.addEventListener("click", downloadSearch);
  document.addEventListener("click", function (event) {
    if (!event.target.closest("#search-saved")) searchSavedEl.open = false;
    if (!event.target.closest("#reader-saved")) readerSavedEl.open = false;
  });
  savedDb().then(function () {
    searchToolsEl.hidden = false;
    renderSearchSavedList();
    syncSearchSaveButton();
  }).catch(function () { searchToolsEl.hidden = true; });

  // The page on screen as one saved item, with the commentaries ticked for it.
  function savedItemFor(position, data) {
    var chosen = chosenReaderCommentaries();
    return Promise.all(chosen.map(function (commentary) {
      return fetchReaderCommentary(commentary, position).then(function (body) {
        return [commentary.id, body];
      }, function () { return null; }); // the page is saved with the commentaries that did load
    })).then(function (pairs) {
      var commentaries = {};
      pairs.filter(Boolean).forEach(function (pair) { commentaries[pair[0]] = pair[1]; });
      return {
        id: savedKey(position), book: position.book, unit: position.unit, page: position.page,
        title: data.citation, titleEn: data.citationEn, kept: true, savedAt: Date.now(),
        data: data, commentaries: commentaries,
      };
    });
  }

  readerSaveBtn.addEventListener("click", function () {
    if (!readerPosition || !readerData || savingNow) return;
    savingNow = true;
    var position = readerPosition;
    var data = readerData;
    var nowSaved = false;
    var step = savedGet(savedKey(position)).then(function (saved) {
      if (saved && isKept(saved)) return savedPut(Object.assign({}, saved, { kept: false })).then(pruneRecent).then(function () { driveDeleted(saved.id); });
      nowSaved = true;
      return savedItemFor(position, data).then(savedPut).then(askToKeepStorage);
    });
    step.then(function () { toast(t(locale, nowSaved ? "reader.toastSaved" : "reader.toastUnsaved")); })
      .catch(function () { toast(t(locale, "reader.saveFailed")); })
      .then(function () {
        savingNow = false;
        syncSaveUI();
      });
  });

  // --- Notes: a few words on a page, in this browser only ---------------------------------------
  //
  // Kept apart from the saved and recent pages, so a note needs no save and outlives their limits: a map
  // from the page's key to its title, where to open it and its notes, as many as the visitor adds.

  var NOTES_KEY = "helech-va-ruach:notes";
  var readerNoteBox = document.getElementById("reader-note-box");
  var readerNoteSummary = document.getElementById("reader-note-summary");
  var readerNoteCount = document.getElementById("reader-note-count");
  var readerNoteList = document.getElementById("reader-note-list");
  var readerNoteAdd = document.getElementById("reader-note-add");
  var noteSaveTimer = null;

  // The notes of every page. The first version kept one a page, as `text`; it reads as a list of one.
  function readNotes() {
    var stored;
    try {
      stored = JSON.parse(localStorage.getItem(NOTES_KEY));
    } catch (err) {
      return {}; // private browsing, or a value that is not JSON: there are no notes
    }
    if (!stored || typeof stored !== "object" || Array.isArray(stored)) return {};
    Object.keys(stored).forEach(function (key) {
      var record = stored[key];
      if (!record || typeof record !== "object") {
        delete stored[key];
        return;
      }
      if (!Array.isArray(record.items)) {
        record.items = typeof record.text === "string" ? [{ text: record.text, at: record.at || 0 }] : [];
      }
      record.items = record.items.filter(function (item) { return item && typeof item.text === "string" && item.text; });
      record.items.forEach(function (item) {
        if (!Number.isInteger(item.part) || item.part < 0) delete item.part;
        if (typeof item.label !== "string" || !("part" in item)) delete item.label;
      });
      if (!record.items.length) delete stored[key];
    });
    return stored;
  }

  function writeNotes(notes) {
    try {
      localStorage.setItem(NOTES_KEY, JSON.stringify(notes));
      return true;
    } catch (err) {
      return false;
    }
  }

  function noteTarget(position, data) {
    return {
      key: savedKey(position), title: data.citation, titleEn: data.citationEn,
      position: { book: position.book, unit: position.unit, page: position.page },
    };
  }

  // The opening words of a paragraph, to say which one a note is about.
  var NOTE_LABEL_WORDS = 5;
  function segmentLabel(index) {
    var segment = readerText.querySelectorAll(".reader-segment")[index];
    if (!segment) return "";
    var words = segment.textContent.trim().split(/\s+/);
    return words.slice(0, NOTE_LABEL_WORDS).join(" ") + (words.length > NOTE_LABEL_WORDS ? "…" : "");
  }

  // One note's field, with a button to remove it. A note on one paragraph (`part` is its place among
  // the page's paragraphs) says which, by its opening words; the label is kept with the note, so it
  // reads the same where the page has no paragraphs.
  function noteItem(text, part, label) {
    var row = el("div", "note-item");
    if (Number.isInteger(part)) {
      row.dataset.part = String(part);
      row.dataset.label = label || segmentLabel(part);
      row.appendChild(el("span", "note-part", row.dataset.label));
    }
    var field = document.createElement("textarea");
    field.className = "input";
    field.rows = 2;
    field.maxLength = 2000;
    field.value = text;
    field.placeholder = t(locale, "reader.noteHint");
    field.addEventListener("input", saveNotesSoon);
    var remove = el("button", "reader-saved-remove", "✕");
    remove.type = "button";
    remove.setAttribute("aria-label", t(locale, "reader.noteRemove"));
    remove.addEventListener("click", function () {
      row.remove();
      saveNotesNow();
    });
    row.appendChild(field);
    row.appendChild(remove);
    return row;
  }

  // What the box holds: the notes with text, each with its paragraph if it has one.
  function fieldItems() {
    return Array.prototype.map.call(readerNoteList.querySelectorAll(".note-item"), function (row) {
      var item = { text: row.querySelector("textarea").value.trim() };
      if (row.dataset.part !== undefined) {
        item.part = Number(row.dataset.part);
        item.label = row.dataset.label;
      }
      return item;
    }).filter(function (item) { return item.text; });
  }

  // The summary says there are notes: a filled chip with their number, and the notes open.
  function markNotes(count) {
    readerNoteBox.toggleAttribute("data-has-note", count > 0);
    readerNoteCount.hidden = count === 0;
    readerNoteCount.textContent = String(count);
  }

  // The box shows the notes of the page on screen.
  function syncNoteBox() {
    readerNoteBox.hidden = !(readerData && readerPosition);
    readerAiToggle.hidden = readerNoteBox.hidden;
    if (readerNoteBox.hidden) return;
    if (readerAiToggle.getAttribute("aria-pressed") === "true") addAiIcons();
    if (readerNoteBox.open) addSegmentPencils();
    if (readerNoteList.contains(document.activeElement)) return;
    var record = readNotes()[savedKey(readerPosition)];
    var items = record ? record.items : [];
    readerNoteList.textContent = "";
    items.forEach(function (item) { readerNoteList.appendChild(noteItem(item.text, item.part, item.label)); });
    readerNoteBox.open = items.length > 0;
    markNotes(items.length);
    markNotedSegments(items);
  }

  // The page's notes are what its fields hold; the page is taken as it is when the visitor types, not
  // when the save runs a moment later.
  function saveNotesSoon() {
    if (!(readerData && readerPosition)) return;
    var target = noteTarget(readerPosition, readerData);
    var items = fieldItems();
    clearTimeout(noteSaveTimer);
    noteSaveTimer = setTimeout(function () { storeNotes(target, items); }, 400);
  }

  function saveNotesNow() {
    if (!(readerData && readerPosition)) return;
    clearTimeout(noteSaveTimer);
    storeNotes(noteTarget(readerPosition, readerData), fieldItems());
  }

  function storeNotes(target, fields) {
    var notes = readNotes();
    var kept = notes[target.key] ? notes[target.key].items : [];
    if (fields.length) {
      notes[target.key] = Object.assign({}, target, {
        items: fields.map(function (field, index) {
          var before = kept[index];
          var unchanged = before && before.text === field.text;
          return Object.assign({}, field, { at: unchanged ? before.at : Date.now() });
        }),
        at: Date.now(),
      });
    } else {
      delete notes[target.key];
      driveDeleted(NOTES_SYNC_PREFIX + target.key);
    }
    if (!writeNotes(notes)) {
      toast(t(locale, "reader.saveFailed"));
      return;
    }
    markNotes(fields.length);
    markNotedSegments(fields);
    renderSavedList();
    if (drive) drive.changed();
  }

  readerNoteAdd.addEventListener("click", function () {
    var row = noteItem("");
    readerNoteList.appendChild(row);
    readerNoteBox.open = true;
    row.querySelector("textarea").focus();
  });

  // While the note box is open, each paragraph of the page has a small pencil: tapping it adds a note
  // about that paragraph to the box (or goes to the one it has). Closed, the page is as it was.
  function addSegmentPencils() {
    readerText.querySelectorAll(".reader-segment").forEach(function (segment, index) {
      if (segment.querySelector(".seg-note")) return;
      var pencil = el("button", "seg-note");
      pencil.type = "button";
      pencil.setAttribute("aria-label", t(locale, "reader.noteOnPart"));
      pencil.addEventListener("click", function () { noteOnSegment(index); });
      segment.insertBefore(pencil, segment.firstChild);
    });
  }

  // The AI button next to the note: while it is on, each paragraph has a small AI icon, and tapping it asks
  // the AI about that paragraph. Off, the page is as it was.
  var readerAiToggle = document.getElementById("reader-ai-toggle");

  function aiPassage(segment) {
    var copy = segment.cloneNode(true);
    copy.querySelectorAll(".seg-note, .seg-ai, details").forEach(function (extra) { extra.remove(); });
    return copy.textContent.replace(/\s+/g, " ").trim();
  }

  function addAiIcons() {
    readerText.querySelectorAll(".reader-segment").forEach(function (segment) {
      if (segment.querySelector(".seg-ai")) return;
      var icon = el("button", "seg-ai");
      icon.type = "button";
      icon.setAttribute("aria-label", t(locale, "reader.aiOnPart"));
      icon.addEventListener("click", function () { openFreeChat(aiPassage(segment)); });
      segment.insertBefore(icon, segment.firstChild);
    });
  }

  readerAiToggle.addEventListener("click", function () {
    var on = readerAiToggle.getAttribute("aria-pressed") !== "true";
    readerAiToggle.setAttribute("aria-pressed", String(on));
    readerText.classList.toggle("ai-open", on);
    if (on) addAiIcons();
  });

  // The pencils of the paragraphs that have a note are coloured.
  function markNotedSegments(items) {
    var noted = items.filter(function (item) { return Number.isInteger(item.part); }).map(function (item) { return item.part; });
    readerText.querySelectorAll(".reader-segment").forEach(function (segment, index) {
      segment.classList.toggle("has-seg-note", noted.indexOf(index) !== -1);
    });
  }

  function noteOnSegment(index) {
    var field = readerNoteList.querySelector('.note-item[data-part="' + index + '"] textarea');
    if (!field) {
      // The empty field the box opens with is not wanted once the note has a paragraph.
      readerNoteList.querySelectorAll(".note-item:not([data-part])").forEach(function (blank) {
        if (!blank.querySelector("textarea").value) blank.remove();
      });
      var row = noteItem("", index);
      readerNoteList.appendChild(row);
      field = row.querySelector("textarea");
    }
    readerNoteBox.scrollIntoView({ block: "center" });
    field.focus({ preventScroll: true });
  }

  // Opening the box on a page with no notes gives it a first, empty field. It is not focused, so a phone's
  // keyboard does not come up until the visitor taps it.
  readerNoteBox.addEventListener("toggle", function () {
    readerText.classList.toggle("notes-open", readerNoteBox.open);
    if (readerNoteBox.open) addSegmentPencils();
    if (readerNoteBox.open && !readerNoteList.children.length) readerNoteList.appendChild(noteItem(""));
  });

  // The pages that have notes, under the saved ones in the saved list.
  function appendNotesToSavedPanel(panel) {
    var notes = readNotes();
    var keys = Object.keys(notes).sort(function (a, b) { return notes[b].at - notes[a].at; });
    if (!keys.length) return;
    panel.appendChild(el("p", "reader-saved-heading", t(locale, "reader.notesHeading")));
    var rows = keys.map(function (key) {
      var note = notes[key];
      var first = note.items[0].text;
      var row = el("div", "reader-saved-row");
      var open = hebrewSpan("button", "reader-saved-open", locale === "he" ? note.title : note.titleEn);
      open.type = "button";
      var excerpt = first.length > 60 ? first.slice(0, 60) + "…" : first;
      if (note.items.length > 1) excerpt += " · " + t(locale, "reader.noteMore", { n: note.items.length - 1 });
      open.appendChild(el("span", "reader-note-excerpt", excerpt));
      open.addEventListener("click", function () {
        readerSavedEl.open = false;
        openReaderPage(note.position, true);
      });
      var remove = el("button", "reader-saved-remove", "✕");
      remove.type = "button";
      remove.setAttribute("aria-label", t(locale, "reader.delete"));
      remove.addEventListener("click", function () {
        if (note.items.length > 1 && !window.confirm(t(locale, "reader.notesDeleteAll", { n: note.items.length }))) return;
        var all = readNotes();
        delete all[key];
        writeNotes(all);
        renderSavedList();
        syncNoteBox();
      });
      row.appendChild(open);
      row.appendChild(remove);
      return row;
    });
    appendLimited(panel, rows, "notes", renderSavedList);
  }

  // A note used to belong to a saved page (and only a saved page could have one): each moves to the notes
  // map once, and the saved page keeps none.
  function migrateSavedNotes() {
    return savedAll().then(function (items) {
      var withNote = items.filter(function (item) { return typeof item.note === "string" && item.note.trim(); });
      if (!withNote.length) return null;
      var notes = readNotes();
      withNote.forEach(function (item) {
        if (!notes[item.id]) {
          notes[item.id] = {
            items: [{ text: item.note.trim(), at: item.savedAt || Date.now() }],
            title: item.title, titleEn: item.titleEn || item.title,
            position: { book: item.book, unit: item.unit, page: item.page }, at: item.savedAt || Date.now(),
          };
        }
      });
      if (!writeNotes(notes)) return null; // keep the notes where they are if they cannot be moved
      return Promise.all(withNote.map(function (item) { return savedPut(Object.assign({}, item, { note: "" })); }));
    });
  }

  savedDb().then(migrateLegacySaved).then(migrateSavedNotes).then(syncSaveUI).catch(function () { /* no IndexedDB: see syncSaveUI */ });

  // The books and their chapters as shipped with the page (scripts/build_library.py): the lists appear at
  // once, even with the server asleep, and only a chapter's text needs it. Where the file is missing the
  // server is asked.
  function loadShippedLibrary() {
    return fetch("/library.json").then(function (r) {
      if (!r.ok) throw new Error("library.json " + r.status);
      return r.json();
    }).then(function (data) {
      data.books.forEach(function (book) { readerUnits[book.id] = { units: book.unitList }; });
      return data.books;
    });
  }

  function loadLibraryFromServer() {
    var disarm = armWaking();
    return apiFetch("/api/library")
      .then(function (r) {
        if (!r.ok) throw new Error("library " + r.status);
        return r.json();
      })
      .then(function (data) { return data.books; })
      .then(function (books) { disarm(); return books; }, function (err) {
        disarm();
        throw err;
      });
  }

  function ensureReaderLibrary() {
    if (readerBooks) return Promise.resolve();
    var shipped = loadShippedLibrary();
    // A visitor with a saved book has its list saved too, and does not wait on a file that may never come.
    var kept = offlineStore ? offlineStore.answer("/api/library") : Promise.resolve(null);
    return kept.then(function (saved) {
      if (!saved) return shipped;
      return Promise.race([shipped, new Promise(function (resolve, reject) {
        setTimeout(function () { reject(new Error("library.json is slow")); }, 2000);
      })]);
    })
      .catch(loadLibraryFromServer)
      .then(function (books) {
        readerBooks = books;
        populateReaderBooks();
      });
  }

  // Opens the reader at a place: the one asked for, else the last read, else the first book.
  function openReader(position, pushHash, highlight, stayPut) {
    showView("read", false);
    return ensureReaderLibrary()
      .then(function () {
        var place = position || readerPosition || loadReaderPosition();
        if (!place || !readerBookInfo(place.book)) place = { book: readerBooks[0].id, unit: "", page: 1 };
        return openReaderPage(place, pushHash, highlight, stayPut);
      })
      .catch(function (err) { showReaderError(err); });
  }

  function stepReader(direction) {
    var target = readerNavigation[direction];
    if (target && readerPosition) openReaderPage({ book: readerPosition.book, unit: target.unit, page: target.page });
  }

  function turnReaderPage(forward) {
    if (readerEl.hidden) return;
    stepReader(forward ? "next" : "prev");
  }

  function readerPagesLeftToRight() {
    return document.documentElement.dir !== "rtl";
  }

  document.addEventListener("keydown", function (event) {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || event.defaultPrevented) return;
    if (document.querySelector("dialog[open]")) return;
    if (event.target.closest && event.target.closest("input, select, textarea, [contenteditable]")) return;
    // Arrow left is "next" when the layout runs right to left, "previous" when it runs left to right.
    turnReaderPage((event.key === "ArrowLeft") === !readerPagesLeftToRight());
  });

  var readerSwipe = null;
  readerEl.addEventListener("touchstart", function (event) {
    var touch = event.touches[0];
    var plain = !event.target.closest("select, input, textarea, button, summary, a, details[open] .reader-saved-panel");
    readerSwipe = event.touches.length === 1 && touch && plain ? { x: touch.clientX, y: touch.clientY, at: Date.now() } : null;
  }, { passive: true });
  readerEl.addEventListener("touchend", function (event) {
    var start = readerSwipe;
    readerSwipe = null;
    var touch = event.changedTouches[0];
    if (!start || !touch) return;
    var dx = touch.clientX - start.x;
    var dy = touch.clientY - start.y;
    var quick = Date.now() - start.at < 600;
    var mostlySideways = Math.abs(dx) >= 70 && Math.abs(dx) >= Math.abs(dy) * 1.8;
    if (!quick || !mostlySideways) return;
    if (window.getSelection && String(window.getSelection())) return; // selecting text, not turning
    // A swipe turns the page as a book does: with a right-to-left layout, dragging to the right goes on.
    turnReaderPage((dx < 0) === readerPagesLeftToRight());
  }, { passive: true });

  // Search inside the book on screen (GET /api/read/search); a result opens its page, at its section.
  var READ_SEARCH_STEP = 30;
  var readerSearchSeq = 0; // a newer search makes an older one's answer stale: it is dropped

  function renderReaderHit(book, hit) {
    var item = el("li", "reader-search-hit");
    var button = el("button", "reader-search-open");
    button.type = "button";
    button.appendChild(el("strong", null, hit.citation));
    var words = el("span", "reader-search-words");
    words.lang = "he";
    words.dir = "rtl";
    words.appendChild(document.createTextNode(hit.before + " "));
    words.appendChild(el("mark", null, hit.match));
    words.appendChild(document.createTextNode(" " + hit.after));
    button.appendChild(words);
    button.addEventListener("click", function () {
      openReaderPage({ book: book, unit: hit.unit.he, page: hit.page }, true, hit.ref);
    });
    item.appendChild(button);
    return item;
  }

  function runReaderSearch(query, offset, list) {
    var book = readerPosition.book;
    var seq = ++readerSearchSeq;
    var params = new URLSearchParams({ book: book, q: query, limit: String(READ_SEARCH_STEP), offset: String(offset) });
    readerSearchResults.setAttribute("aria-busy", "true");
    return apiFetch("/api/read/search?" + params.toString())
      .then(function (r) {
        return r.json().then(function (body) {
          if (!r.ok) throw new Error(body.error || t(locale, "reader.searchError"));
          return body;
        });
      })
      .then(function (body) {
        if (seq !== readerSearchSeq) return;
        if (!list && !body.results.length) {
          readerSearchResults.textContent = "";
          readerSearchResults.appendChild(el("p", "reader-search-none", t(locale, "reader.searchNone")));
          return;
        }
        if (!list) {
          readerSearchResults.textContent = "";
          list = el("ol", "reader-search-list");
          readerSearchResults.appendChild(list);
        }
        body.results.forEach(function (hit) { list.appendChild(renderReaderHit(book, hit)); });
        var more = readerSearchResults.querySelector(".reader-search-more");
        if (more) more.remove();
        if (body.more) {
          more = el("button", "copy reader-search-more", t(locale, "reader.searchMore"));
          more.type = "button";
          more.addEventListener("click", function () { runReaderSearch(query, offset + READ_SEARCH_STEP, list); });
          readerSearchResults.appendChild(more);
        }
      })
      .catch(function (err) {
        if (seq !== readerSearchSeq) return;
        readerSearchResults.textContent = "";
        readerSearchResults.appendChild(errorNotice(err));
      })
      .then(function () { if (seq === readerSearchSeq) readerSearchResults.setAttribute("aria-busy", "false"); });
  }

  // Search in every book that is loaded (GET /api/search/all): the books with matches, most first. The
  // server never waits for a book to load, so some may still be pending; searching again finds them.
  function runAllBooksSearch(query) {
    var seq = ++readerSearchSeq;
    readerSearchResults.setAttribute("aria-busy", "true");
    return apiFetch("/api/search/all?" + new URLSearchParams({ q: query }).toString())
      .then(function (r) {
        return r.json().then(function (body) {
          if (!r.ok) throw new Error(body.error || t(locale, "reader.searchError"));
          return body;
        });
      })
      .then(function (body) {
        if (seq !== readerSearchSeq) return;
        readerSearchResults.textContent = "";
        if (!body.books.length) readerSearchResults.appendChild(el("p", "reader-search-none", t(locale, "reader.searchNone")));
        body.books.forEach(function (book) {
          var group = el("section", "reader-search-book");
          group.appendChild(el("h3", "reader-search-book-title", localizedName(book.he, book.en) + " · " + book.total));
          var list = el("ol", "reader-search-list");
          book.results.forEach(function (hit) { list.appendChild(renderReaderHit(book.id, hit)); });
          group.appendChild(list);
          readerSearchResults.appendChild(group);
        });
        if (body.pending) {
          readerSearchResults.appendChild(el("p", "reader-search-none", plural(locale, "reader.searchPending", body.pending)));
          var again = el("button", "copy reader-search-more", t(locale, "reader.searchAgain"));
          again.type = "button";
          again.addEventListener("click", function () { runAllBooksSearch(query); });
          readerSearchResults.appendChild(again);
        }
      })
      .catch(function (err) {
        if (seq !== readerSearchSeq) return;
        readerSearchResults.textContent = "";
        readerSearchResults.appendChild(errorNotice(err));
      })
      .then(function () { if (seq === readerSearchSeq) readerSearchResults.setAttribute("aria-busy", "false"); });
  }

  // The search box has three reaches, picked on the button beside it: this page (looks in the text on
  // screen and marks every match; a match stays within one text node), this book and all books (the
  // text search, whose results show under the box).
  var readerSearchForm = document.getElementById("reader-search-form");
  var readerSearchInput = document.getElementById("reader-search-input");
  var readerScopeButton = document.getElementById("reader-scope-button");
  var readerScopeMenu = document.getElementById("reader-scope-menu");
  var readerFindStatus = document.getElementById("reader-find-status");
  var readerFindCount = document.getElementById("reader-find-count");
  var readerFindPrev = document.getElementById("reader-find-prev");
  var readerFindNext = document.getElementById("reader-find-next");
  var findScope = "page";
  var findState = { query: "", hits: [], index: -1, anchor: null };

  // With `full`, a kubutz or a holam on a letter other than vav also reads as the vav that unpointed
  // spelling writes there.
  function foldMarks(text, full) {
    var folded = "";
    var map = [];
    var letter = "";
    for (var i = 0; i < text.length; i += 1) {
      if (/[֑-ׇ]/.test(text[i])) {
        var vowel = text[i] === "\u05BB" || (text[i] === "\u05B9" && letter !== "ו");
        if (full && vowel && text[i + 1] !== "ו") {
          folded += "ו";
          map.push(i);
        }
        continue;
      }
      letter = text[i];
      folded += letter.toLowerCase();
      map.push(i);
    }
    return { folded: folded, map: map };
  }

  // Where `needle` stands in the text as printed, or else in its fuller spelling: [from, to) pairs.
  function findSpans(text, needle) {
    var spansIn = function (seen) {
      var spans = [];
      for (var at = seen.folded.indexOf(needle); at !== -1; at = seen.folded.indexOf(needle, at + needle.length)) {
        spans.push([seen.map[at], seen.map[at + needle.length - 1] + 1]);
      }
      return spans;
    };
    var spans = spansIn(foldMarks(text));
    spansIn(foldMarks(text, true)).forEach(function (span) {
      if (!spans.some(function (other) { return span[0] < other[1] && other[0] < span[1]; })) spans.push(span);
    });
    return spans.sort(function (a, b) { return a[0] - b[0]; });
  }

  function clearFindMarks() {
    Array.prototype.forEach.call(readerText.querySelectorAll("mark.find-hit"), function (mark) {
      var parent = mark.parentNode;
      parent.replaceChild(document.createTextNode(mark.textContent), mark);
      parent.normalize();
    });
    findState = { query: "", hits: [], index: -1, anchor: null };
    showFindControls();
  }

  function markMatches(query) {
    clearFindMarks();
    var needle = foldMarks(query).folded.trim();
    if (!needle) return [];
    var nodes = [];
    var walker = document.createTreeWalker(readerText, NodeFilter.SHOW_TEXT, {
      acceptNode: function (node) {
        return node.parentElement.closest(".reader-position, summary, button, .credit-fold, .study-links, [hidden]") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
      },
    });
    while (walker.nextNode()) nodes.push(walker.currentNode);
    var hits = [];
    nodes.forEach(function (node) {
      var made = [];
      findSpans(node.data, needle).reverse().forEach(function (span) {
        var from = span[0];
        var to = span[1];
        while (to < node.data.length && /[֑-ׇ]/.test(node.data[to])) to += 1;
        var range = document.createRange();
        range.setStart(node, from);
        range.setEnd(node, to);
        var mark = document.createElement("mark");
        mark.className = "find-hit";
        range.surroundContents(mark);
        made.unshift(mark);
      });
      hits = hits.concat(made);
    });
    return hits;
  }

  // The count and the two arrows sit inside the search box, and only once a search has found something.
  function showFindControls() {
    var found = findState.hits.length > 0;
    readerFindCount.hidden = !found;
    readerFindPrev.hidden = !found;
    readerFindNext.hidden = !found;
    document.getElementById("reader-search-form").classList.toggle("is-finding", found);
    readerFindCount.textContent = found ? (findState.index + 1) + "/" + findState.hits.length : "";
  }

  function showFindStatus(text, action) {
    readerFindStatus.textContent = text;
    if (action) {
      var button = el("button", "copy", action.label);
      button.type = "button";
      button.addEventListener("click", action.run);
      readerFindStatus.appendChild(document.createTextNode(" "));
      readerFindStatus.appendChild(button);
    }
    readerFindStatus.hidden = !text;
  }

  // A match can be inside a commentary that is folded: open it, or there is nothing to see.
  function revealHit(mark) {
    for (var fold = mark.closest("details:not([open])"); fold; fold = fold.parentElement.closest("details:not([open])")) fold.open = true;
  }

  function stepToHit(step) {
    var hits = findState.hits;
    if (!hits.length) return;
    if (findState.index >= 0) hits[findState.index].classList.remove("current");
    findState.index = (findState.index + step + hits.length) % hits.length;
    var mark = hits[findState.index];
    mark.classList.add("current");
    revealHit(mark);
    mark.scrollIntoView({ block: "center" });
    showFindControls();
  }

  // Finds a word or a phrase in the text on screen, ignoring niqqud and cantillation; the same query
  // again steps to the next match.
  function findOnScreen(query) {
    if (findState.query === query && findState.hits.length && findState.anchor === readerData) {
      stepToHit(1);
      return;
    }
    var hits = markMatches(query);
    findObserver.takeRecords();
    findState = { query: query, hits: hits, index: -1, anchor: readerData };
    showFindStatus(hits.length ? "" : t(locale, "reader.find.none"));
    stepToHit(1);
    showFindControls();
  }

  // Marks the words again on a text that changed, staying on the match the reader is at if it is still there.
  function refreshFind() {
    var query = findState.query;
    var current = findState.anchor === readerData ? findState.hits[findState.index] : null;
    var holder = current && current.isConnected ? current.parentElement : null;
    var place = holder ? findState.hits.filter(function (hit) { return hit.parentElement === holder; }).indexOf(current) : -1;
    var hits = markMatches(query);
    var kept = holder ? hits.filter(function (hit) { return hit.parentElement === holder; })[place] : null;
    if (kept) kept.classList.add("current");
    findState = { query: query, hits: hits, index: kept ? hits.indexOf(kept) : -1, anchor: readerData };
    showFindControls();
    showFindStatus(hits.length ? "" : t(locale, "reader.find.none"));
  }

  // A page turned or redrawn, or a commentary that arrived after the search: the same words are marked
  // on the new text (without scrolling: the page opens at its top, and the arrows step to the matches).
  var findObserver = new MutationObserver(function (changes) {
    if (!findState.query) return;
    var needle = foldMarks(findState.query).folded.trim();
    var stale = findState.anchor !== readerData || findState.hits.some(function (hit) { return !hit.isConnected; }) ||
      changes.some(function (change) {
        return change.type === "attributes" || Array.prototype.some.call(change.addedNodes, function (node) {
          return findSpans(node.textContent, needle).length > 0;
        });
      });
    if (!stale) return;
    refreshFind();
    findObserver.takeRecords(); // the marks themselves
  });
  findObserver.observe(readerText, { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden"] });

  readerSearchInput.addEventListener("input", function () {
    if (readerSearchInput.value.trim()) return;
    clearFindMarks();
    showFindStatus("");
  });
  readerFindPrev.addEventListener("click", function () { stepToHit(-1); });
  readerFindNext.addEventListener("click", function () { stepToHit(1); });

  // The reach of the search is chosen from a small menu on the button beside the box.
  function setFindScope(scope) {
    findScope = scope;
    clearFindMarks();
    showFindStatus("");
    syncReaderSearch();
  }

  function closeScopeMenu() {
    readerScopeMenu.hidden = true;
    readerScopeButton.setAttribute("aria-expanded", "false");
  }

  readerScopeButton.addEventListener("click", function () {
    var open = readerScopeMenu.hidden;
    readerScopeMenu.hidden = !open;
    readerScopeButton.setAttribute("aria-expanded", String(open));
  });
  Array.prototype.forEach.call(readerScopeMenu.querySelectorAll("[data-scope]"), function (item) {
    item.addEventListener("click", function () {
      closeScopeMenu();
      setFindScope(item.dataset.scope);
    });
  });
  document.addEventListener("click", function (event) {
    if (!readerScopeMenu.hidden && !event.target.closest(".reader-scope")) closeScopeMenu();
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && !readerScopeMenu.hidden) {
      closeScopeMenu();
      readerScopeButton.focus();
    }
  });

  function syncScopeMenu(hiddenScopes) {
    Array.prototype.forEach.call(readerScopeMenu.querySelectorAll("[data-scope]"), function (item) {
      item.hidden = hiddenScopes.indexOf(item.dataset.scope) !== -1;
      item.setAttribute("aria-selected", String(item.dataset.scope === findScope));
    });
    document.getElementById("reader-scope-label").textContent = t(locale, "reader.search.scope." + findScope);
    readerSearchInput.placeholder = t(locale, "reader.search.placeholder." + findScope);
  }

  readerSearchForm.addEventListener("submit", function (event) {
    event.preventDefault();
    var query = readerSearchInput.value.trim();
    if (!query) return;
    if (findScope === "page") findOnScreen(query);
    else if (findScope === "all") runAllBooksSearch(query);
    else if (readerPosition) runReaderSearch(query, 0, null);
  });

  function syncReaderSearch() {
    if (!readerScopeMenu) return;
    syncScopeMenu([]);
  }

  syncReaderSearch();

  // The book a field of study opens on; one not named here opens on the first of its books.
  var GROUP_DEFAULT_BOOKS = { chasidut: "tanya" };

  readerGroupButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      readerGroup = button.getAttribute("data-group");
      populateReaderBooks();
      var inGroup = readerBooks.filter(function (book) { return readerGroupOf(book) === readerGroup; });
      var first = inGroup.filter(function (book) { return book.id === GROUP_DEFAULT_BOOKS[readerGroup]; })[0] || inGroup[0];
      readerSearchSeq++;
      readerSearchResults.textContent = "";
      var kept = bookmarks.latest(function (id) {
        return inGroup.some(function (book) { return book.id === id.split("|")[0]; });
      });
      if (kept) {
        openBookmark(kept);
        return;
      }
      // The controls are where the visitor already is: the page does not scroll away from them.
      if (first) openReaderPage({ book: first.id, unit: "", page: 1 }, undefined, undefined, true);
    });
  });

  readerBookSelect.addEventListener("change", function () {
    readerSearchSeq++;
    readerSearchResults.textContent = "";
    var kept = bookmarks.latest(function (id) { return id.split("|")[0] === readerBookSelect.value; });
    if (kept) {
      openBookmark(kept);
      return;
    }
    openReaderPage({ book: readerBookSelect.value, unit: "", page: 1 }, undefined, undefined, true);
  });
  readerUnitSelect.addEventListener("change", function () {
    var kept = bookmarks.latest(function (id) { return id === readerPosition.book + "|" + readerUnitSelect.value; });
    if (kept) {
      openBookmark(kept);
      return;
    }
    openReaderPage({ book: readerPosition.book, unit: readerUnitSelect.value, page: 1 }, undefined, undefined, true);
  });
  readerPick.addEventListener("change", function () {
    openReaderPage({ book: readerPosition.book, unit: readerPosition.unit, page: Number(readerPick.value) }, undefined, undefined, true);
  });
  readerEl.addEventListener("click", function (event) {
    if (event.target.closest(".reader-prev")) stepReader("prev");
    if (event.target.closest(".reader-next")) stepReader("next");
  });

  // --- Daily study ----------------------------------------------------------------
  //
  // What a worldwide cycle (Rambam Yomi, Kitzur Shulchan Arukh Yomi, ...) reaches on a date
  // (GET /api/daily), as pages the reader opens. A page this edition lacks is listed with a
  // link to Sefaria instead. The cycle and date are in the address (#/daily/<cycle>/<date>).

  var DAILY_STORAGE_KEY = "helech-va-ruach:daily";
  var dailyEl = document.getElementById("daily");
  var dailyCycleSelect = document.getElementById("daily-cycle");
  var dailyHeading = document.getElementById("daily-heading");
  var dailyRange = document.getElementById("daily-range");
  var dailyList = document.getElementById("daily-list");
  var dailyCycles = null; // GET /api/daily/cycles
  var dailyPosition = null; // {cycle, date} on screen
  var dailyShown = []; // the portions of the day on screen
  var dailyOpened = null; // {cycle, date, keys}: the day last opened in the reader, and the pages it is made of

  // A day of a cycle as the reader can open it: its first available page and the pages it is made of; null
  // when the day has no page. The shipped window is used when it has the day, else the server is asked.
  function studyDayOf(date, portions) {
    var open = (portions || []).filter(function (portion) { return portion.book && portion.available; });
    if (!open.length) return null;
    return { date: date, position: { book: open[0].book, unit: open[0].unit, page: open[0].page }, keys: open.map(savedKey) };
  }

  function fetchStudyDay(cycle, date) {
    return loadDailyWindow(cycle).then(function (shipped) {
      var day = shipped && shipped.days[date];
      if (day) return studyDayOf(date, day.portions);
      return apiFetch("/api/daily?" + new URLSearchParams({ cycle: cycle, date: date }).toString()).then(function (r) {
        return r.ok ? r.json().then(function (body) { return studyDayOf(date, body.portions); }) : null;
      });
    }).catch(function () { return null; });
  }

  // --- Repeat the day before ---------------------------------------------------
  // A day opened from the calendar offers one button in the reader: the study of the day before, and then
  // back to the day that was opened.
  var PREVIOUS_DAY_SEARCH = 7; // days to look back for one that has a page in the reader
  var readerDay = null; // { cycle, days: [opened, before], showing: 0 | 1, seen }
  var readerDayBtn = document.getElementById("reader-day-switch");
  var readerDayLabel = document.getElementById("reader-day-switch-label");

  // The nearest earlier day of the cycle with something to open: { date, position, keys }, or null.
  function previousStudyDay(cycle, date) {
    function look(step, from) {
      if (step > PREVIOUS_DAY_SEARCH) return Promise.resolve(null);
      var iso = isoDate(addDays(parseIsoDate(from), -1));
      return fetchStudyDay(cycle, iso).then(function (found) {
        return found ? found : look(step + 1, iso);
      });
    }
    return look(1, date);
  }

  function startReaderDay(cycle, day) {
    var current = { cycle: cycle, days: [day], showing: 0, seen: false };
    readerDay = current;
    previousStudyDay(cycle, day.date).then(function (before) {
      if (readerDay !== current || !before) return;
      current.days.push(before);
      syncReaderDayButton();
    });
  }

  // Shown while the reader is on one of the two days; leaving them (another book or page) ends it.
  function syncReaderDayButton() {
    if (!readerDayBtn) return;
    var shown = readerDay && readerDay.days[readerDay.showing];
    var onDay = Boolean(shown && readerPosition && shown.keys.indexOf(savedKey(readerPosition)) !== -1);
    if (onDay) readerDay.seen = true;
    else if (readerDay && readerDay.seen) readerDay = null;
    readerDayBtn.hidden = !(onDay && readerDay.days.length === 2);
    if (readerDayBtn.hidden) return;
    var opened = readerDay.days[0].date === isoDate(new Date());
    var key = readerDay.showing === 0 ? (opened ? "reader.dayPrev" : "reader.dayPrevOther") : (opened ? "reader.dayBack" : "reader.dayBackOther");
    readerDayLabel.textContent = t(locale, key);
  }

  readerDayBtn.addEventListener("click", function () {
    if (!readerDay || readerDay.days.length < 2) return;
    readerDay.showing = 1 - readerDay.showing;
    readerDay.seen = false; // the reader is on the old page until the new one is drawn
    var shown = readerDay.days[readerDay.showing];
    dailyOpened = { cycle: readerDay.cycle, date: shown.date, keys: shown.keys };
    openReader(shown.position, true);
  });

  function isoDate(date) {
    // The visitor's own calendar day, not the UTC one toISOString would give.
    var pad = function (n) { return String(n).padStart(2, "0"); };
    return date.getFullYear() + "-" + pad(date.getMonth() + 1) + "-" + pad(date.getDate());
  }

  function parseIsoDate(text) {
    var parts = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text);
    return parts ? new Date(Number(parts[1]), Number(parts[2]) - 1, Number(parts[3])) : null;
  }

  // A date on the Hebrew calendar, from the browser's own calendar data: no server, works offline.
  function hebrewDateParts(date) {
    var parts = {};
    new Intl.DateTimeFormat(locale + "-u-ca-hebrew", { day: "numeric", month: "long", year: "numeric" })
      .formatToParts(date).forEach(function (part) { parts[part.type] = part.value; });
    return { day: Number(parts.day), month: parts.month, year: Number(parts.relatedYear || parts.year) };
  }

  function hebrewDayLabel(day) {
    return locale === "he" ? hebrewNumeral(day) : String(day);
  }

  // The year in Hebrew letters without its thousands: "תשפ״ז".
  function hebrewYearLabel(year) {
    return locale === "he" ? hebrewNumeral(year % 1000) : String(year);
  }

  function formatDailyHeading(text) {
    var date = parseIsoDate(text);
    var gregorian = new Intl.DateTimeFormat(locale, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
    var hebrew = hebrewDateParts(date);
    return gregorian.format(date) + " · " + hebrewDayLabel(hebrew.day) + " " + hebrew.month + " " + hebrewYearLabel(hebrew.year);
  }

  function dailyHash(position) {
    return "#/daily/" + encodeURIComponent(position.cycle) + "/" + position.date;
  }

  function dailyPositionFromHash() {
    var match = /^#\/daily\/([^/]+)\/(\d{4}-\d{2}-\d{2})$/.exec(location.hash);
    if (!match) return null;
    try {
      return { cycle: decodeURIComponent(match[1]), date: match[2] };
    } catch (err) {
      return null;
    }
  }

  function loadDailyCycle() {
    try {
      return localStorage.getItem(DAILY_STORAGE_KEY) || "";
    } catch (err) {
      return "";
    }
  }

  function saveDailyCycle(cycle) {
    try {
      localStorage.setItem(DAILY_STORAGE_KEY, cycle);
    } catch (err) {
      /* the choice holds until the page is reloaded */
    }
  }

  function populateDailyCycles() {
    dailyCycleSelect.textContent = "";
    dailyCycles.forEach(function (cycle) {
      var option = document.createElement("option");
      option.value = cycle.id;
      option.textContent = localizedName(cycle.he, cycle.en);
      dailyCycleSelect.appendChild(option);
    });
  }

  var dailyActions = document.getElementById("daily-learned").parentNode;

  function dailyOpenButton(portion) {
    var open = el("button", "copy copy-open", t(locale, "daily.open"));
    open.type = "button";
    open.addEventListener("click", function () {
      dailyOpened = {
        cycle: dailyPosition.cycle,
        date: dailyPosition.date,
        keys: dailyShown.filter(function (shown) { return shown.book && shown.available; }).map(savedKey),
      };
      startReaderDay(dailyPosition.cycle, { date: dailyPosition.date, position: { book: portion.book, unit: portion.unit, page: portion.page }, keys: dailyOpened.keys });
      openReader({ book: portion.book, unit: portion.unit, page: portion.page }, true);
    });
    return open;
  }

  // inActions: the page's one open button sits beside "learned" instead of in the list.
  function dailyItem(portion, inActions) {
    var item = el("li", "daily-item" + (portion.book && !portion.available ? " unavailable" : ""));
    item.appendChild(hebrewSpan("span", "daily-label", locale === "he" ? portion.labelHe : portion.labelEn));
    if (portion.book && portion.available) {
      if (!inActions) item.appendChild(dailyOpenButton(portion));
      // A page on this device opens at once, with no connection: the button says so while the rest loads.
      savedGet(savedKey(portion)).then(function (copy) {
        if (!(copy && copy.data)) return;
        item.classList.add("ready");
        item.appendChild(el("span", "daily-ready", t(locale, "daily.ready")));
      }).catch(function () { /* no copy is shown as ready */ });
    } else if (portion.book && /^https:\/\//.test(portion.sefariaUrl || "")) {
      item.appendChild(el("p", "daily-note", t(locale, "daily.unavailable")));
      var link = el("a", "copy", t(locale, "daily.sefaria"));
      link.href = httpsUrl(portion.sefariaUrl);
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      item.appendChild(link);
    }
    return item;
  }

  // What was marked learned on one calendar date, from the marks the reader and the daily calendar already
  // keep (each remembers when it was made): nothing extra is stored, so unmarking removes the entry here too.
  // An entry is {key} for a page of the reader, or {cycle, date} for a day marked in the calendar.
  var learnedLogCache = { raw: null, byDate: {} };
  var LEARNED_PAGE_SHAPE = /^[\w-]+\|[^|]{1,80}\|[1-9]\d{0,3}$/;

  function learnedLogByDate() {
    var byDate = {};
    function add(when, entry) {
      if (typeof when !== "string") return;
      var time = new Date(when);
      if (isNaN(time.getTime())) return;
      var day = isoDate(time);
      (byDate[day] = byDate[day] || []).push(entry);
    }
    var pages = readLearnedPages();
    Object.keys(pages).forEach(function (key) {
      if (LEARNED_PAGE_SHAPE.test(key)) add(pages[key], { key: key });
    });
    var days = readLearned();
    Object.keys(days).forEach(function (mark) {
      var cut = mark.indexOf("|");
      add(days[mark], { cycle: mark.slice(0, cut), date: mark.slice(cut + 1) });
    });
    return byDate;
  }

  function learnedOn(date) {
    var raw;
    try {
      raw = localStorage.getItem(LEARNED_PAGES_KEY) + "\n" + localStorage.getItem(LEARNED_KEY);
    } catch (err) {
      return []; // private browsing: nothing is logged
    }
    if (raw !== learnedLogCache.raw) learnedLogCache = { raw: raw, byDate: learnedLogByDate() };
    return learnedLogCache.byDate[date] || [];
  }

  // "book|unit|page": the book, and the unit and page as the reader's title shows them.
  function learnedPageLabel(key) {
    var parts = key.split("|");
    var book = readerBookInfo(parts[0]);
    var page = locale === "he" ? hebrewNumeral(Number(parts[2])) : parts[2];
    if (locale === "he" || !book) return parts[1] + " " + page;
    // Units are named in Hebrew only. A unit that opens with the book's own name ("משנה תורה, הלכות שבועות",
    // or the Kitzur whose unit is the book) is not given the book's name twice.
    var unit = parts[1];
    if (unit.indexOf(book.he.split(" ")[0]) === 0) {
      var comma = unit.indexOf(", ");
      return comma === -1 ? book.en + " " + page : book.en + ", " + unit.slice(comma + 2) + " " + page;
    }
    return book.en + ", " + unit + " " + page;
  }

  function learnedEntryLabel(entry, shownDate) {
    if (entry.key) return learnedPageLabel(entry.key);
    var cycle = (dailyCycles || []).filter(function (c) { return c.id === entry.cycle; })[0];
    var name = cycle ? localizedName(cycle.he, cycle.en) : entry.cycle;
    if (entry.date === shownDate) return name;
    return name + " (" + new Date(entry.date + "T00:00:00").toLocaleDateString(locale, { day: "numeric", month: "short" }) + ")";
  }

  function renderLearnedLog(date) {
    var entries = learnedOn(date);
    var log = document.getElementById("daily-learned-log");
    log.hidden = entries.length === 0;
    log.textContent = entries.length
      ? t(locale, "daily.learnedOnDay") + ": " + entries.map(function (entry) { return learnedEntryLabel(entry, date); }).join(" · ")
      : "";
    // Outside Hebrew the book names come from the library, which the reader loads when it opens.
    if (locale !== "he" && !readerBooks && entries.some(function (entry) { return entry.key; })) {
      ensureReaderLibrary().then(function () { renderLearnedLog(date); }, function () { /* the Hebrew names stay */ });
    }
  }

  function renderDaily(position, data, error) {
    dailyHeading.textContent = formatDailyHeading(position.date);
    dailyList.textContent = "";
    var staleOpen = dailyActions.querySelector(".copy-open");
    if (staleOpen) staleOpen.remove();
    var cycle = (dailyCycles || []).filter(function (c) { return c.id === position.cycle; })[0];
    dailyRange.textContent = cycle
      ? t(locale, "daily.range", { first: cycle.firstDay, last: cycle.lastDay })
      : "";
    if (error) {
      dailyList.appendChild(el("li", "daily-item", error));
    } else {
      dailyShown = data.portions;
      var openable = data.portions.filter(function (portion) { return portion.book && portion.available; });
      var single = openable.length === 1 ? openable[0] : null;
      data.portions.forEach(function (portion) { dailyList.appendChild(dailyItem(portion, portion === single)); });
      if (single) dailyActions.insertBefore(dailyOpenButton(single), dailyActions.firstChild);
    }
    dailyList.setAttribute("aria-busy", "false");
    renderLearnedLog(position.date);
  }

  function openDailyDay(position, pushHash) {
    dailyPosition = position;
    if (pushHash !== false && location.hash !== dailyHash(position)) history.pushState(null, "", dailyHash(position));
    // An answer for a day or cycle the visitor has already left must not be drawn over the newer one.
    var show = function (data, error) {
      if (position === dailyPosition) renderDaily(position, data, error);
    };
    dailyCycleSelect.value = position.cycle;
    saveDailyCycle(position.cycle);
    dailyList.setAttribute("aria-busy", "true");
    syncCalendarKind();
    syncLearnedButton();
    syncDailyKavanu();
    var shown = parseIsoDate(position.date);
    if (shown && (shown < calSpan().first || shown > calSpan().last)) calAnchor = shown;
    refreshCalendar();
    var disarm = armWaking();
    var params = new URLSearchParams({ cycle: position.cycle, date: position.date });
    return loadDailyWindow(position.cycle)
      .then(function (shipped) {
        var day = shipped && shipped.days[position.date];
        if (day) return show(day, null);
        return apiFetch("/api/daily?" + params.toString()).then(function (r) {
          return r.json().then(function (body) {
            if (r.ok) return show(body, null);
            show(null, body.code === "no_reading" ? t(locale, "daily.none") : body.error);
          });
        });
      })
      .catch(function (err) { show(null, errorMessage(err)); })
      .then(disarm);
  }

  // The cycles as shipped with the page (scripts/build_calendar.py), so the picker and the calendar
  // appear with the server asleep; where the file is missing the server is asked.
  // The next weeks of a cycle, with their pages, shipped with the page (scripts/build_daily_window.py): the
  // daily view and the pages of the days ahead need no server. `null` when there is no file for the cycle.
  var dailyWindows = {};

  function loadDailyWindow(cycle) {
    if (!dailyWindows[cycle]) {
      dailyWindows[cycle] = fetch("/daily/" + encodeURIComponent(cycle) + ".json")
        .then(function (r) {
          if (!r.ok) throw new Error("daily window " + r.status);
          return r.json();
        })
        .catch(function () { return null; });
    }
    return dailyWindows[cycle];
  }

  // The pages of this week's days in the cycle the visitor follows are fetched in the background, one at a
  // time, and kept as `ahead` pages: from the shipped window when it has them, else from the server. The
  // run is tried again while the page stays open if the server is still waking.
  var AHEAD_DAYS = 7;
  var AHEAD_RETRY_MS = [15000, 30000, 60000, 60000, 120000, 120000];

  function aheadPortions(cycle, dates) {
    return loadDailyWindow(cycle).then(function (shipped) {
      return dates.reduce(function (done, date) {
        return done.then(function (found) {
          var day = shipped && shipped.days[date];
          if (day) return found.concat(day.portions);
          return apiFetch("/api/daily?" + new URLSearchParams({ cycle: cycle, date: date }).toString())
            .then(function (r) { return r.ok ? r.json() : { portions: [] }; })
            .then(function (body) { return found.concat(body.portions); });
        });
      }, Promise.resolve([])).then(function (portions) { return { shipped: shipped, portions: portions }; });
    });
  }

  function fetchAheadPage(shipped, place) {
    var kept = shipped && shipped.pages[savedKey(place)];
    if (kept) return Promise.resolve(kept);
    var params = new URLSearchParams({ book: place.book, unit: place.unit, page: String(place.page) });
    return apiFetch("/api/read?" + params.toString()).then(function (r) {
      if (!r.ok) throw new Error("page " + r.status);
      return r.json();
    });
  }

  function prepareAheadPages() {
    if (navigator.connection && navigator.connection.saveData) return Promise.resolve();
    var dates = [];
    for (var offset = 0; offset < AHEAD_DAYS; offset++) dates.push(isoDate(addDays(new Date(), offset)));
    return savedDb().then(function () { return loadShippedCycles().catch(loadCyclesFromServer); }).then(function (data) {
      var ids = data.cycles.map(function (c) { return c.id; });
      var cycle = ids.indexOf(loadDailyCycle()) === -1 ? ids[0] : loadDailyCycle();
      return Promise.all([aheadPortions(cycle, dates), savedAll()]);
    }).then(function (loaded) {
      var seen = {};
      var wanted = loaded[0].portions.filter(function (portion) {
        if (!(portion.book && portion.available) || seen[savedKey(portion)]) return false;
        seen[savedKey(portion)] = true;
        return true;
      }).slice(0, AHEAD_LIMIT);
      var held = {};
      loaded[1].forEach(function (item) { held[item.id] = true; });
      var missing = wanted.filter(function (portion) { return !held[savedKey(portion)]; });
      return dropStaleAhead(wanted.map(savedKey)).then(function () {
        // One at a time: the server may be waking, and the visitor's own request should not queue behind many.
        return missing.reduce(function (done, portion) {
          var place = { book: portion.book, unit: portion.unit, page: portion.page };
          return done.then(function () {
            return fetchAheadPage(loaded[0].shipped, place).then(function (data) { return keepAhead(place, data); });
          });
        }, Promise.resolve()).then(function () { if (missing.length) askToKeepStorage(); });
      }).then(function () {
        return wanted.length ? loadShippedLibrary() : null; // the reader opens no page without it: the worker keeps it
      });
    });
  }

  function keepAheadReady(attempt) {
    prepareAheadPages().then(function () {
      // The day on screen shows its buttons as ready once their pages are on the device.
      if (!dailyEl.hidden && dailyPosition) openDailyDay(dailyPosition, false);
    }).catch(function (error) {
      if (error && error.message === "no indexedDB") return; // nothing can be kept here: do not try again
      var wait = AHEAD_RETRY_MS[attempt];
      if (wait !== undefined) setTimeout(function () { keepAheadReady(attempt + 1); }, wait);
    });
  }

  function loadShippedCycles() {
    return fetch("/calendar/cycles.json").then(function (r) {
      if (!r.ok) throw new Error("cycles.json " + r.status);
      return r.json();
    });
  }

  function loadCyclesFromServer() {
    return apiFetch("/api/daily/cycles").then(function (r) {
      if (!r.ok) throw new Error("cycles " + r.status);
      return r.json();
    });
  }

  // Opens the daily view at a cycle and date: those asked for, else the last cycle used, today.
  function openDaily(position, pushHash) {
    showView("daily", false);
    var ready = dailyCycles
      ? Promise.resolve()
      : loadShippedCycles()
          .catch(loadCyclesFromServer)
          .then(function (data) {
            dailyCycles = data.cycles;
            populateDailyCycles();
          });
    return ready
      .then(function () {
        var known = function (id) { return dailyCycles.some(function (c) { return c.id === id; }); };
        var cycle = position && known(position.cycle) ? position.cycle : null;
        cycle = cycle || (dailyPosition && dailyPosition.cycle) || (known(loadDailyCycle()) ? loadDailyCycle() : dailyCycles[0].id);
        var day = (position && position.date) || (dailyPosition && dailyPosition.date) || isoDate(new Date());
        if (position && position.cycle && !known(position.cycle)) {
          toast(t(locale, "route.notFound"));
          history.replaceState(null, "", dailyHash({ cycle: cycle, date: day }));
        }
        return openDailyDay({ cycle: cycle, date: day }, pushHash);
      })
      .catch(function (err) { renderDaily({ cycle: "", date: isoDate(new Date()) }, null, errorMessage(err)); });
  }

  // --- Daily: the month (Gregorian or Hebrew), what has been learned, and Az Kavanu ---------------

  var CAL_KIND_KEY = "helech-va-ruach:calendar";
  var LEARNED_KEY = "helech-va-ruach:learned";
  var KAVANU_CONTEXT_KEY = "kavanu-return";
  var calGrid = document.getElementById("cal-grid");
  var calTitle = document.getElementById("cal-title");
  var calKindButtons = Array.prototype.slice.call(document.querySelectorAll("#daily-kind button"));
  var dailyLearnedBtn = document.getElementById("daily-learned");
  var dailyKavanuBtn = document.getElementById("daily-kavanu");
  var calKind = "gregorian";
  var calAnchor = new Date(); // any day of the month on screen
  var calLabels = {}; // "cycle|date" -> {he, en}, for the months fetched
  var calFetched = {}; // "cycle|YYYY-MM" -> true
  var calRequest = 0; // a newer month asked for makes an older answer stale

  try {
    if (localStorage.getItem(CAL_KIND_KEY) === "hebrew") calKind = "hebrew";
  } catch (err) {
    /* the Gregorian month */
  }

  // The learned days from storage: only keys of the form "cycle|YYYY-MM-DD" with a time as the value.
  function readLearned() {
    var clean = {};
    try {
      var stored = JSON.parse(localStorage.getItem(LEARNED_KEY));
      if (!stored || typeof stored !== "object" || Array.isArray(stored)) return clean;
      Object.keys(stored).forEach(function (key) {
        if (/^[\w-]+\|\d{4}-\d{2}-\d{2}$/.test(key) && typeof stored[key] === "string") clean[key] = stored[key];
      });
    } catch (err) {
      /* nothing marked that can be read */
    }
    return clean;
  }

  function isLearned(cycle, date) {
    return Boolean(readLearned()[cycle + "|" + date]);
  }

  function setLearned(cycle, date, learned) {
    var all = readLearned();
    if (learned) all[cycle + "|" + date] = new Date().toISOString();
    else delete all[cycle + "|" + date];
    try {
      localStorage.setItem(LEARNED_KEY, JSON.stringify(all));
      if (drive) drive.changed();
      return true;
    } catch (err) {
      return false;
    }
  }

  function hebrewDayNumber(date) {
    return Number(new Intl.DateTimeFormat("en-u-ca-hebrew-nu-latn", { day: "numeric" }).format(date));
  }

  function addDays(date, days) {
    return new Date(date.getFullYear(), date.getMonth(), date.getDate() + days);
  }

  // The first and last day of the month on screen: a Gregorian month, or a Hebrew one.
  function calSpan() {
    if (calKind === "gregorian") {
      return {
        first: new Date(calAnchor.getFullYear(), calAnchor.getMonth(), 1),
        last: new Date(calAnchor.getFullYear(), calAnchor.getMonth() + 1, 0),
      };
    }
    var first = new Date(calAnchor.getFullYear(), calAnchor.getMonth(), calAnchor.getDate());
    while (hebrewDayNumber(first) !== 1) first = addDays(first, -1);
    var last = first;
    while (hebrewDayNumber(addDays(last, 1)) !== 1) last = addDays(last, 1);
    return { first: first, last: last };
  }

  // The month in the calendar that leads, and the months of the other beside it.
  function renderCalTitle(span) {
    var gregorianMonth = function (date, withYear) {
      return new Intl.DateTimeFormat(locale, withYear ? { month: "long", year: "numeric" } : { month: "long" }).format(date);
    };
    var first = hebrewDateParts(span.first);
    var last = hebrewDateParts(span.last);
    var hebrewMonths = (first.month === last.month ? first.month : first.month + " – " + last.month) + " " + hebrewYearLabel(last.year);
    var gregorianMonths = span.first.getMonth() === span.last.getMonth()
      ? gregorianMonth(span.first, true)
      : gregorianMonth(span.first, span.first.getFullYear() !== span.last.getFullYear()) + " – " + gregorianMonth(span.last, true);
    var leadsHebrew = calKind === "hebrew";
    calTitle.textContent = "";
    calTitle.appendChild(el("span", "cal-title-main", leadsHebrew ? first.month + " " + hebrewYearLabel(first.year) : gregorianMonths));
    calTitle.appendChild(el("span", "cal-title-hebrew", leadsHebrew ? gregorianMonths : hebrewMonths));
  }

  function calMonthKeys(span) {
    var keys = [];
    for (var day = span.first; day <= span.last; day = addDays(day, 1)) {
      var key = isoDate(day).slice(0, 7);
      if (keys.indexOf(key) === -1) keys.push(key);
    }
    return keys;
  }

  // The cycle's days as shipped with the page (scripts/build_calendar.py): every month at once, with no
  // wait on the server. Resolves to false where the file is missing, and the months are then asked for.
  var calendarFiles = {};

  function loadCalendarFile(cycle) {
    if (!calendarFiles[cycle]) {
      calendarFiles[cycle] = fetch("/calendar/" + encodeURIComponent(cycle) + ".json")
        .then(function (r) {
          if (!r.ok) throw new Error("calendar " + r.status);
          return r.json();
        })
        .then(function (data) {
          Object.keys(data.days).forEach(function (date) {
            calLabels[cycle + "|" + date] = { he: data.days[date][0], en: data.days[date][1] };
          });
          return true;
        })
        .catch(function () { return false; });
    }
    return calendarFiles[cycle];
  }

  function fetchCalendarMonths(cycle, keys) {
    return loadCalendarFile(cycle).then(function (shipped) {
      return shipped ? null : fetchCalendarMonthsFromApi(cycle, keys);
    });
  }

  function fetchCalendarMonthsFromApi(cycle, keys) {
    return Promise.all(keys.map(function (key) {
      if (calFetched[cycle + "|" + key]) return null;
      return apiFetch("/api/daily/month?" + new URLSearchParams({ cycle: cycle, month: key }).toString())
        .then(function (r) {
          if (!r.ok) throw new Error("month " + r.status);
          return r.json();
        })
        .then(function (data) {
          data.days.forEach(function (day) { calLabels[cycle + "|" + day.date] = { he: day.labelHe, en: day.labelEn }; });
          calFetched[cycle + "|" + key] = true;
        });
    }));
  }

  // The number of a day in the calendar that leads, with the other calendar's date beside it; the
  // first of a month in either calendar names that month.
  function calDayNumber(date) {
    var hebrew = hebrewDateParts(date);
    var hebrewText = hebrewDayLabel(hebrew.day) + (hebrew.day === 1 ? " " + hebrew.month : "");
    var gregorianText = String(date.getDate()) +
      (date.getDate() === 1 ? " " + new Intl.DateTimeFormat(locale, { month: "short" }).format(date) : "");
    var hebrewLeads = calKind === "hebrew";
    var number = el("span", "dafyomi-num", hebrewLeads ? hebrewText : String(date.getDate()));
    number.appendChild(el("span", "dafyomi-hebrew", " · " + (hebrewLeads ? gregorianText : hebrewText)));
    if (learnedOn(isoDate(date)).length) {
      var dot = el("span", "dafyomi-logged", "•");
      dot.title = t(locale, "daily.learnedOnDay");
      number.appendChild(dot);
    }
    return number;
  }

  function renderCalendarGrid(cycle, span) {
    calGrid.textContent = "";
    calGrid.dir = locale === "he" ? "rtl" : "ltr";
    renderCalTitle(span);
    var weekday = new Intl.DateTimeFormat(locale, { weekday: "short" });
    for (var w = 0; w < 7; w++) calGrid.appendChild(el("span", "dafyomi-weekday", weekday.format(new Date(2023, 0, 1 + w))));
    for (var blank = 0; blank < span.first.getDay(); blank++) calGrid.appendChild(el("span"));
    var today = isoDate(new Date());
    for (var day = span.first; day <= span.last; day = addDays(day, 1)) {
      var iso = isoDate(day);
      var label = calLabels[cycle + "|" + iso];
      var cell = el("button", "dafyomi-day");
      cell.type = "button";
      cell.disabled = !label;
      if (iso === today) cell.classList.add("today");
      if (dailyPosition && iso === dailyPosition.date) cell.classList.add("selected");
      var learned = Boolean(label) && isLearned(cycle, iso);
      if (learned) cell.classList.add("done");
      var number = calDayNumber(day);
      if (learned) number.appendChild(el("span", "dafyomi-done", " ✓"));
      cell.appendChild(number);
      if (label) {
        // The cell is small: "Mishneh Torah, Laws of Oaths 1" is shown as "Oaths 1".
        var full = locale === "he" ? label.he : label.en;
        var short = (full.split(", ").slice(1).join(", ") || full).replace(/^(הלכות|Laws of) /, "");
        cell.appendChild(hebrewSpan("span", "dafyomi-daf", short));
        cell.title = full;
      } else {
        cell.title = t(locale, "daily.noReading");
      }
      cell.addEventListener("click", function (target) {
        return function () { openDailyDay({ cycle: dailyCycleSelect.value, date: target }); };
      }(iso));
      calGrid.appendChild(cell);
    }
  }

  // Draws the month around calAnchor for the cycle on screen, fetching what it lacks.
  function refreshCalendar() {
    if (!dailyPosition) return Promise.resolve();
    var cycle = dailyPosition.cycle;
    var span = calSpan();
    var request = ++calRequest;
    calGrid.setAttribute("aria-busy", "true");
    return fetchCalendarMonths(cycle, calMonthKeys(span))
      .then(function () {
        if (request === calRequest) renderCalendarGrid(cycle, span);
      })
      .catch(function () {
        if (request === calRequest) renderCalendarGrid(cycle, span);
      })
      .then(function () { if (request === calRequest) calGrid.setAttribute("aria-busy", "false"); });
  }

  function syncCalendarKind() {
    calKindButtons.forEach(function (button) {
      button.setAttribute("aria-pressed", String(button.getAttribute("data-kind") === calKind));
    });
  }

  calKindButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      calKind = button.getAttribute("data-kind");
      try {
        localStorage.setItem(CAL_KIND_KEY, calKind);
      } catch (err) {
        /* kept until the page is reloaded */
      }
      syncCalendarKind();
      refreshCalendar();
    });
  });
  document.getElementById("cal-prev").addEventListener("click", function () {
    calAnchor = addDays(calSpan().first, -1);
    refreshCalendar();
  });
  document.getElementById("cal-next").addEventListener("click", function () {
    calAnchor = addDays(calSpan().last, 1);
    refreshCalendar();
  });

  // What has been learned in the cycle on screen: the days marked, the streak ending today (or
  // yesterday, while today is still open), and the longest streak.
  function learnedDates(cycle) {
    var prefix = cycle + "|";
    return Object.keys(readLearned())
      .filter(function (key) { return key.indexOf(prefix) === 0; })
      .map(function (key) { return key.slice(prefix.length); })
      .sort();
  }

  function renderLearnedStats() {
    var el_ = document.getElementById("daily-stats");
    if (!dailyPosition) { el_.textContent = ""; return; }
    var dates = learnedDates(dailyPosition.cycle);
    var marked = {};
    dates.forEach(function (date) { marked[date] = true; });
    var best = 0;
    var run = 0;
    var previous = null;
    dates.forEach(function (date) {
      run = previous && shiftIso(previous, 1) === date ? run + 1 : 1;
      best = Math.max(best, run);
      previous = date;
    });
    var day = isoDate(new Date());
    if (!marked[day]) day = shiftIso(day, -1);
    var streak = 0;
    while (marked[day]) { streak++; day = shiftIso(day, -1); }
    el_.textContent = dates.length
      ? t(locale, "daily.stats", { days: plural(locale, "daily.learnedDays", dates.length), streak: streak, best: best })
      : "";
  }

  function shiftIso(text, days) {
    return isoDate(addDays(parseIsoDate(text), days));
  }


  function icsText(value) {
    return String(value).replace(/\\/g, "\\\\").replace(/;/g, "\\;").replace(/,/g, "\\,").replace(/\r?\n/g, "\\n");
  }

  function dailyCycleName() {
    var cycle = (dailyCycles || []).filter(function (c) { return dailyPosition && c.id === dailyPosition.cycle; })[0];
    return cycle ? localizedName(cycle.he, cycle.en) : "";
  }

  // --- The daily reminder: times, days and how to be reminded ------------------------------------
  // The reminder is set in a card below the calendar: one or more reminders, each a time of day with its own weekdays (none: every
  // day) and a few more options. It can be added to the device's calendar (a file, or a Google Calendar
  // link) or shown by this app as a notification while it is open.
  var REMINDER_STORAGE_KEY = "helech-va-ruach:reminder-time";
  var MAX_REMINDERS = 6;
  var REMINDER_EVENT_MINUTES = 15;
  var REMINDER_ALARMS = [0, 10, 15, 30, 60];
  var RRULE_DAYS = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"];

  var dailyReminderAppBtn = document.getElementById("daily-reminder-app");
  var dailyReminderState = document.getElementById("daily-reminder-state");
  var reminderItemsEl = document.getElementById("reminder-items");
  var reminderGoogleEl = document.getElementById("reminder-google");
  var reminderTitleInput = document.getElementById("reminder-title");
  var reminderFirstInput = document.getElementById("reminder-first");
  var reminderEndType = document.getElementById("reminder-end-type");
  var reminderUntilInput = document.getElementById("reminder-until");
  var reminderCountInput = document.getElementById("reminder-count");
  var reminderAlarmSelect = document.getElementById("reminder-alarm");
  var reminderDetailsInput = document.getElementById("reminder-details");
  var reminderTimers = [];

  function pad2(n) {
    return String(n).padStart(2, "0");
  }

  function dayStamp(date) {
    return date.getFullYear() + pad2(date.getMonth() + 1) + pad2(date.getDate());
  }

  function localStamp(date) {
    return dayStamp(date) + "T" + pad2(date.getHours()) + pad2(date.getMinutes()) + "00";
  }

  function dateFromInput(value) {
    var parts = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
    return parts ? new Date(Number(parts[1]), Number(parts[2]) - 1, Number(parts[3])) : null;
  }

  function timeParts(time) {
    var parts = /^(\d{2}):(\d{2})$/.exec(time);
    if (!parts) throw new Error("reminder time must look like HH:MM");
    return [Number(parts[1]), Number(parts[2])];
  }

  // The first day on or after `from` that is one of `days` (every day when none are chosen).
  // The first day on or after `from` that is one of `days` (every day when none are chosen).
  function firstReminderDay(from, days) {
    var day = new Date(from.getFullYear(), from.getMonth(), from.getDate());
    for (var step = 0; step < 7 && days.length && days.indexOf(day.getDay()) === -1; step++) day.setDate(day.getDate() + 1);
    return day;
  }

  function reminderRule(options, days) {
    var rule = days.length
      ? "FREQ=WEEKLY;BYDAY=" + days.map(function (day) { return RRULE_DAYS[day]; }).join(",")
      : "FREQ=DAILY";
    if (options.endType === "until") rule += ";UNTIL=" + dayStamp(options.until) + "T235959";
    else if (options.endType === "count") rule += ";COUNT=" + options.count;
    return rule;
  }

  function reminderDescription(options) {
    return options.details ? options.details + "\n" + options.url : options.url;
  }

  // One repeating event per time of day, at a local clock time ("floating", so it follows the phone's zone).
  // One repeating event per reminder, at a local clock time ("floating", so it follows the phone's zone).
  function dailyReminderIcs(options, now) {
    var stamp = now.toISOString().replace(/[-:]/g, "").replace(/\.\d+Z$/, "Z");
    var lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//helech-va-ruach//daily//EN"];
    options.items.forEach(function (item, index) {
      var clock = timeParts(item.time);
      var start = firstReminderDay(options.first, item.days);
      lines.push(
        "BEGIN:VEVENT",
        "UID:daily-" + index + "-" + dayStamp(start) + pad2(clock[0]) + pad2(clock[1]) + "@" + location.host,
        "DTSTAMP:" + stamp,
        "DTSTART:" + dayStamp(start) + "T" + pad2(clock[0]) + pad2(clock[1]) + "00",
        "DURATION:PT" + REMINDER_EVENT_MINUTES + "M",
        "RRULE:" + reminderRule(options, item.days),
        "SUMMARY:" + icsText(options.title),
        "URL:" + options.url,
        "DESCRIPTION:" + icsText(reminderDescription(options))
      );
      if (options.alarm !== null) {
        lines.push("BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:" + icsText(options.title), "TRIGGER:" + (options.alarm ? "-PT" + options.alarm + "M" : "PT0M"), "END:VALARM");
      }
      lines.push("END:VEVENT");
    });
    lines.push("END:VCALENDAR", "");
    return lines.join("\r\n");
  }

  // A Google Calendar link carries one event, so each time of day gets its own.
  // A Google Calendar link carries one event, so each reminder gets its own.
  function googleReminderUrl(options, item) {
    var clock = timeParts(item.time);
    var begin = firstReminderDay(options.first, item.days);
    begin.setHours(clock[0], clock[1], 0, 0);
    var end = new Date(begin.getTime() + REMINDER_EVENT_MINUTES * 60 * 1000);
    var params = new URLSearchParams({
      action: "TEMPLATE",
      text: options.title,
      dates: localStamp(begin) + "/" + localStamp(end),
      details: reminderDescription(options),
      recur: "RRULE:" + reminderRule(options, item.days)
    });
    return "https://calendar.google.com/calendar/render?" + params.toString();
  }

  function defaultReminderTitle() {
    return t(locale, "daily.reminderTitle", { cycle: dailyCycleName() });
  }



  var CLOCK_ICON = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>';

  function clampDigits(text, max) {
    var kept = text.replace(/\D/g, "").slice(0, 2);
    return kept !== "" && Number(kept) > max ? String(max) : kept;
  }

  // The hour and minutes are plain number fields: a browser's own time field follows the phone's
  // locale and shows "8 PM" in a Hebrew page. The clock button opens the phone's picker to fill them.
  function buildTimeField(time) {
    var parts = time.split(":");
    var field = el("span", "time-field");
    field.dir = "ltr";
    var hour = el("input");
    var minute = el("input");
    hour.className = "time-hour";
    minute.className = "time-minute";
    [hour, minute].forEach(function (input) {
      input.type = "text";
      input.inputMode = "numeric";
      input.autocomplete = "off";
      input.maxLength = 2;
    });
    hour.value = parts[0];
    minute.value = parts[1];
    hour.setAttribute("aria-label", t(locale, "daily.reminderHour"));
    minute.setAttribute("aria-label", t(locale, "daily.reminderMinute"));
    hour.addEventListener("input", function () { hour.value = clampDigits(hour.value, 23); });
    minute.addEventListener("input", function () { minute.value = clampDigits(minute.value, 59); });
    [hour, minute].forEach(function (input) {
      input.addEventListener("blur", function () {
        input.value = pad2(Number(input.value) || 0);
        refreshReminder();
      });
    });
    var native = el("input", "time-native");
    native.type = "time";
    native.tabIndex = -1;
    native.setAttribute("aria-hidden", "true");
    native.value = time;
    native.addEventListener("change", function () {
      var picked = native.value.split(":");
      if (picked.length !== 2) return;
      hour.value = picked[0];
      minute.value = picked[1];
      refreshReminder();
    });
    var clock = el("button", "time-clock");
    clock.type = "button";
    clock.innerHTML = CLOCK_ICON;
    clock.setAttribute("aria-label", t(locale, "daily.reminderClock"));
    clock.addEventListener("click", function () {
      native.value = pad2(Number(hour.value) || 0) + ":" + pad2(Number(minute.value) || 0);
      if (typeof native.showPicker === "function") native.showPicker();
      else native.focus();
    });
    field.appendChild(hour);
    field.appendChild(el("span", "", ":"));
    field.appendChild(minute);
    field.appendChild(clock);
    field.appendChild(native);
    return field;
  }

  function buildDayChips(days) {
    var group = el("div", "reminder-days");
    group.setAttribute("role", "group");
    group.setAttribute("aria-label", t(locale, "daily.reminderDays"));
    var all = el("button", "day-toggle day-all", t(locale, "daily.reminderAllDays"));
    all.type = "button";
    all.setAttribute("aria-pressed", String(days.length === 0));
    group.appendChild(all);
    for (var day = 0; day < 7; day++) {
      var button = el("button", "day-toggle", weekdayName(day, true));
      button.type = "button";
      button.dataset.day = String(day);
      button.setAttribute("aria-pressed", String(days.indexOf(day) !== -1));
      group.appendChild(button);
    }
    return group;
  }

  function buildReminderItem(item, removable) {
    var row = el("div", "reminder-item");
    var when = el("div", "reminder-item-time");
    when.appendChild(el("span", "reminder-field-label", t(locale, "daily.reminderTime")));
    when.appendChild(buildTimeField(item.time));
    if (removable) {
      var remove = el("button", "copy reminder-remove", t(locale, "daily.reminderRemove"));
      remove.type = "button";
      when.appendChild(remove);
    }
    row.appendChild(when);
    row.appendChild(buildDayChips(item.days));
    return row;
  }

  function readReminderItem(row) {
    var hour = row.querySelector(".time-hour").value;
    var minute = row.querySelector(".time-minute").value;
    var days = Array.prototype.filter.call(row.querySelectorAll(".day-toggle[data-day]"), function (button) {
      return button.getAttribute("aria-pressed") === "true";
    }).map(function (button) { return Number(button.dataset.day); });
    return { time: pad2(Number(hour) || 0) + ":" + pad2(Number(minute) || 0), days: days };
  }

  function chosenReminderItems() {
    return Array.prototype.map.call(reminderItemsEl.children, readReminderItem);
  }

  function renderReminderItems(items) {
    reminderItemsEl.textContent = "";
    items.forEach(function (item, index) { reminderItemsEl.appendChild(buildReminderItem(item, index > 0)); });
    document.getElementById("reminder-add-time").hidden = items.length >= MAX_REMINDERS;
  }

  // A new reminder starts an hour after the last one, with the same days, wrapping past midnight.
  function nextReminderItem(items) {
    var last = items[items.length - 1];
    var clock = timeParts(last.time);
    return { time: pad2((clock[0] + 1) % 24) + ":" + pad2(clock[1]), days: last.days.slice() };
  }

  function readReminderOptions() {
    var first = dateFromInput(reminderFirstInput.value) || new Date();
    return {
      title: reminderTitleInput.value.trim() || defaultReminderTitle(),
      details: reminderDetailsInput.value.trim(),
      url: pageUrl(""),
      items: chosenReminderItems(),
      first: first,
      endType: reminderEndType.value,
      until: dateFromInput(reminderUntilInput.value) || first,
      count: Math.max(1, Math.floor(Number(reminderCountInput.value)) || 1),
      alarm: reminderAlarmSelect.value === "none" ? null : Number(reminderAlarmSelect.value)
    };
  }



  // Row 0 keeps the ids the page and its tests know the first time by; the others can be removed.

  // A new time starts an hour after the last one, wrapping past midnight.

  var HEBREW_DAY_LETTERS = ["א", "ב", "ג", "ד", "ה", "ו", "ש"];

  // The chips use one letter in Hebrew so all seven days and "every day" fit on a phone line.
  function weekdayName(day, brief) {
    if (brief && locale === "he") return HEBREW_DAY_LETTERS[day];
    return new Date(2023, 0, 1 + day).toLocaleDateString(locale, { weekday: "short" });
  }

  function renderReminderTexts() {
    var chosen = reminderAlarmSelect.value || "0";
    reminderAlarmSelect.textContent = "";
    reminderAlarmSelect.appendChild(new Option(t(locale, "daily.reminderAlarmNone"), "none"));
    reminderAlarmSelect.appendChild(new Option(t(locale, "daily.reminderAlarmStart"), "0"));
    REMINDER_ALARMS.slice(1).forEach(function (minutes) {
      reminderAlarmSelect.appendChild(new Option(t(locale, "daily.reminderAlarmMinutes", { n: minutes }), String(minutes)));
    });
    reminderAlarmSelect.value = chosen;
    reminderTitleInput.placeholder = defaultReminderTitle();
    refreshReminder();
  }

  function syncReminderEnd() {
    reminderUntilInput.hidden = reminderEndType.value !== "until";
    reminderCountInput.hidden = reminderEndType.value !== "count";
  }

  function validDays(days) {
    return Array.isArray(days) ? days.filter(function (day) { return day >= 0 && day <= 6; }) : [];
  }

  // Older versions kept "HH:MM", then {times, days}; both are read as reminders with their own days.
  function readStoredReminder() {
    try {
      var raw = localStorage.getItem(REMINDER_STORAGE_KEY);
      if (!raw) return null;
      var isTime = function (time) { return typeof time === "string" && /^\d{2}:\d{2}$/.test(time); };
      if (isTime(raw)) return { items: [{ time: raw, days: [] }] };
      var stored = JSON.parse(raw);
      var items = stored && Array.isArray(stored.items)
        ? stored.items.filter(function (item) { return item && isTime(item.time); }).map(function (item) { return { time: item.time, days: validDays(item.days) }; })
        : stored && Array.isArray(stored.times)
          ? stored.times.filter(isTime).map(function (time) { return { time: time, days: validDays(stored.days) }; })
          : [];
      return items.length ? { items: items.slice(0, MAX_REMINDERS) } : null;
    } catch (err) {
      return null;
    }
  }

  function describeItem(item) {
    var days = item.days.length ? item.days.map(function (day) { return weekdayName(day); }).join(" ") : t(locale, "daily.reminderEveryDay");
    return item.time + " · " + days;
  }

  function describeReminder(reminder) {
    return reminder.items.map(describeItem).join("; ");
  }

  function renderReminderState() {
    var stored = readStoredReminder();
    dailyReminderAppBtn.setAttribute("aria-pressed", String(Boolean(stored)));
    dailyReminderAppBtn.textContent = t(locale, stored ? "daily.reminderAppOff" : "daily.reminderApp");
    dailyReminderState.textContent = stored ? t(locale, "daily.reminderAppOn", { when: describeReminder(stored) }) : "";
  }

  // The Google Calendar links follow the form, so a tap opens the event as it is set now.
  // The Google Calendar links follow the form, so a tap opens the event as it is set now.
  function refreshReminder() {
    var options = readReminderOptions();
    reminderGoogleEl.textContent = "";
    options.items.forEach(function (item) {
      var label = t(locale, "daily.reminderGoogle") + (options.items.length > 1 ? " · " + item.time : "");
      var link = el("a", "copy reminder-google-link", label);
      link.href = googleReminderUrl(options, item);
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      reminderGoogleEl.appendChild(link);
    });
  }

  function msUntilReminder(time, days, now) {
    var clock = timeParts(time);
    for (var step = 0; step <= 7; step++) {
      var candidate = new Date(now.getFullYear(), now.getMonth(), now.getDate() + step, clock[0], clock[1], 0, 0);
      if (candidate.getTime() > now.getTime() && (!days.length || days.indexOf(candidate.getDay()) !== -1)) return candidate.getTime() - now.getTime();
    }
    throw new Error("no day to remind on");
  }

  function showReminderNotification() {
    var title = t(locale, "daily.reminderAppTitle");
    var options = { body: document.title, tag: "daily-reminder", icon: "/icons/icon-192.png" };
    var worker = "serviceWorker" in navigator ? navigator.serviceWorker.getRegistration() : Promise.resolve(null);
    // Chrome on Android only allows notifications that the service worker shows.
    return worker.then(function (registration) {
      if (registration) return registration.showNotification(title, options);
      new Notification(title, options);
      return null;
    });
  }

  function armAppReminder() {
    reminderTimers.forEach(clearTimeout);
    reminderTimers = [];
    var stored = readStoredReminder();
    if (!stored || !("Notification" in window) || Notification.permission !== "granted") return;
    stored.items.forEach(function (item) {
      reminderTimers.push(setTimeout(function () {
        showReminderNotification().catch(function () {});
        armAppReminder();
      }, msUntilReminder(item.time, item.days, new Date())));
    });
  }

  // The Android app schedules the saved reminders with the system (mobile/src/native.js).
  function announceReminderChange() {
    document.dispatchEvent(new CustomEvent("reminder-changed"));
  }

  dailyReminderAppBtn.addEventListener("click", function () {
    if (readStoredReminder()) {
      try { localStorage.removeItem(REMINDER_STORAGE_KEY); } catch (err) { /* stays on until the next visit */ }
      armAppReminder();
      announceReminderChange();
      renderReminderState();
      return;
    }
    if (!("Notification" in window)) {
      toast(t(locale, "daily.reminderAppUnsupported"), 5000);
      return;
    }
    Notification.requestPermission().then(function (permission) {
      if (permission !== "granted") {
        toast(t(locale, "daily.reminderAppDenied"), 5000);
        return;
      }
      var reminder = { items: chosenReminderItems() };
      try { localStorage.setItem(REMINDER_STORAGE_KEY, JSON.stringify(reminder)); } catch (err) {
        toast(t(locale, "daily.reminderAppUnsupported"), 5000);
        return;
      }
      armAppReminder();
      announceReminderChange();
      renderReminderState();
      toast(t(locale, "daily.reminderAppSet", { when: describeReminder(reminder) }), 4000);
    });
  });

  // The file is saved the way the Az Kavanu app does; the link is attached so every browser keeps its name.
  function saveReminderFile(text) {
    // The Android app has no downloads (mobile/src/native.js).
    if (window.SHARE_FILE) {
      window.SHARE_FILE("daily-reminder.ics", text);
      return;
    }
    var link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([text], { type: "text/calendar;charset=utf-8" }));
    link.download = "daily-reminder.ics";
    link.style.display = "none";
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(function () { URL.revokeObjectURL(link.href); }, 5000);
  }

  document.getElementById("daily-reminder-save").addEventListener("click", function () {
    saveReminderFile(dailyReminderIcs(readReminderOptions(), new Date()));
    toast(t(locale, "daily.reminderToast"), 4000);
  });

  document.getElementById("reminder-add-time").addEventListener("click", function () {
    var items = chosenReminderItems();
    renderReminderItems(items.concat(nextReminderItem(items)));
    refreshReminder();
  });
  // Tapping "every day" clears the days; choosing all seven means the same, so it is shown that way.
  reminderItemsEl.addEventListener("click", function (event) {
    var button = event.target.closest("button");
    if (!button) return;
    var row = button.closest(".reminder-item");
    if (button.classList.contains("reminder-remove")) {
      row.remove();
      document.getElementById("reminder-add-time").hidden = false;
    } else if (button.classList.contains("day-toggle")) {
      if (!button.classList.contains("day-all")) button.setAttribute("aria-pressed", String(button.getAttribute("aria-pressed") !== "true"));
      var chosen = readReminderItem(row).days;
      var days = button.classList.contains("day-all") || chosen.length === 7 ? [] : chosen;
      row.replaceChild(buildDayChips(days), row.querySelector(".reminder-days"));
    } else {
      return;
    }
    refreshReminder();
  });
  document.getElementById("daily-reminder-card").addEventListener("change", function () {
    syncReminderEnd();
    refreshReminder();
  });
  document.getElementById("daily-reminder-card").addEventListener("input", function (event) {
    if (event.target.matches("input, textarea")) refreshReminder();
  });

  (function restoreReminder() {
    var stored = readStoredReminder();
    renderReminderItems(stored ? stored.items : [{ time: "08:00", days: [] }]);
    renderReminderTexts();
    var today = new Date();
    reminderFirstInput.value = today.getFullYear() + "-" + pad2(today.getMonth() + 1) + "-" + pad2(today.getDate());
    syncReminderEnd();
    refreshReminder();
    renderReminderState();
    armAppReminder();
    window.addEventListener(LOCALE_CHANGED_EVENT, function () {
      renderReminderItems(chosenReminderItems());
      renderReminderTexts();
      renderReminderState();
    });
  })();

  function syncLearnedButton() {
    var learned = dailyPosition ? isLearned(dailyPosition.cycle, dailyPosition.date) : false;
    dailyLearnedBtn.setAttribute("aria-pressed", String(learned));
    dailyLearnedBtn.textContent = t(locale, learned ? "daily.learnedYes" : "daily.markLearned");
    renderLearnedStats();
  }

  dailyLearnedBtn.addEventListener("click", function () {
    if (!dailyPosition) return;
    setLearned(dailyPosition.cycle, dailyPosition.date, !isLearned(dailyPosition.cycle, dailyPosition.date));
    askToKeepStorage();
    syncLearnedButton();
    refreshCalendar();
  });

  // Az Kavanu opens a page with ?kavanu=<track>&day=<date>. That is kept for this tab only, and
  // while it is there the daily view offers a button that marks the day learned and returns to it.
  (function keepKavanuContext() {
    var query = new URLSearchParams(location.search);
    if (!query.has("kavanu")) return;
    var track = query.get("kavanu");
    var day = query.get("day");
    if (/^[\w:.-]{1,100}$/.test(track) && /^\d{4}-\d{2}-\d{2}$/.test(day || "")) {
      try {
        sessionStorage.setItem(KAVANU_CONTEXT_KEY, JSON.stringify({ track: track, day: day }));
      } catch (err) {
        /* no return button, nothing else is lost */
      }
    }
    history.replaceState(null, "", location.pathname + location.hash);
  })();

  function readKavanuContext() {
    try {
      var stored = JSON.parse(sessionStorage.getItem(KAVANU_CONTEXT_KEY));
      return stored && typeof stored.track === "string" && typeof stored.day === "string" ? stored : null;
    } catch (err) {
      return null;
    }
  }

  // The button belongs to the day Az Kavanu sent the visitor to, which is the first one shown: not to
  // whatever day or cycle the tab is on later.
  function onKavanuDay() {
    var context = readKavanuContext();
    if (!context || !dailyPosition) return false;
    var day = dailyPosition.cycle + "|" + dailyPosition.date;
    if (!context.shown) {
      context.shown = day;
      try {
        sessionStorage.setItem(KAVANU_CONTEXT_KEY, JSON.stringify(context));
      } catch (err) {
        return true; // shown on this page too; nothing else is lost
      }
    }
    return context.shown === day;
  }

  function syncDailyKavanu() {
    dailyKavanuBtn.hidden = !onKavanuDay();
  }

  dailyKavanuBtn.addEventListener("click", function () {
    var context = readKavanuContext();
    if (!context) return;
    // The day alone, not its pages: a day is often a few halakhot of a siman, and the siman was not learned by them.
    if (dailyPosition) setLearned(dailyPosition.cycle, dailyPosition.date, true);
    try {
      sessionStorage.removeItem(KAVANU_CONTEXT_KEY);
    } catch (err) {
      /* the button stays until the tab is closed */
    }
    location.href = window.KAVANU_BASE + "/#done=" + encodeURIComponent(context.track) + "&day=" + context.day;
  });

  dailyCycleSelect.addEventListener("change", function () {
    openDailyDay({ cycle: dailyCycleSelect.value, date: dailyPosition.date });
  });
  document.getElementById("daily-today").addEventListener("click", function () {
    calAnchor = new Date();
    openDailyDay({ cycle: dailyPosition.cycle, date: isoDate(new Date()) });
  });

  // --- Views -------------------------------------------------------------------

  var viewTabs = document.getElementById("view-tabs");
  var searchSections = [document.getElementById("search-form"), document.getElementById("search-head"), results];

  function showView(name, pushHash) {
    currentView = name;
    readerEl.hidden = name !== "read";
    dailyEl.hidden = name !== "daily";
    searchSections.forEach(function (section) { section.hidden = name !== "search"; });
    document.getElementById("waking").hidden = true;
    viewTabs.querySelectorAll(".view-tab").forEach(function (tab) {
      var on = tab.dataset.view === name;
      tab.classList.toggle("active", on);
      tab.setAttribute("aria-pressed", String(on));
    });
    renderFooterAttribution();
    if (pushHash !== false && name === "search" && /^#\/(read|daily)\//.test(location.hash)) {
      history.pushState(null, "", location.pathname);
    }
  }

  viewTabs.addEventListener("click", function (event) {
    var tab = event.target.closest(".view-tab");
    if (!tab) return;
    if (tab.dataset.view === "read") {
      bookmarks.arrive();
      if (!openBookmarkFromAfar()) openReader(null, true, null, true);
    } else if (tab.dataset.view === "daily") openDaily(null, true);
    else showView("search");
  });

  // --- Wiring ------------------------------------------------------------

  clearBtn.addEventListener("click", clearSearch);

  // Keeps the button in step while typing, not just after a search.
  input.addEventListener("input", function () {
    syncClearButton();
    autosizeInput();
  });

  // A <textarea> doesn't submit its form on Enter -- it inserts a newline.
  // Queries here are always single-line, so Enter submits like the old
  // <input> did; Shift+Enter is left alone in case someone pastes/edits
  // multi-line text before searching.
  input.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      form.requestSubmit ? form.requestSubmit() : runSearch(input.value);
    }
  });

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    input.blur();
    runSearch(input.value);
  });

  document.getElementById("examples").addEventListener("click", function (event) {
    var chip = event.target.closest(".chip");
    if (chip) runSearch(chip.dataset.q);
  });

  function fromHash() {
    var match = /^#q=(.*)$/.exec(location.hash);
    return match ? decodeURIComponent(match[1]) : "";
  }

  // Followed as a link, the skip link's "#main" would be read as a route below and send a
  // reader on a page back to search, so it only moves focus.
  document.querySelector(".skip-link").addEventListener("click", function (event) {
    event.preventDefault();
    document.getElementById("main").focus();
  });

  window.addEventListener("popstate", function () {
    var position = readerPositionFromHash();
    if (position) {
      openReader(position, false);
      return;
    }
    var day = dailyPositionFromHash();
    if (day) {
      openDaily(day, false);
      return;
    }
    showView("search", false);
    var query = fromHash();
    if (query) runSearch(query, false);
  });

  // Populate the unit filter, grouped by work. Re-callable so a
  // language switch can relabel the options (unit/work names switch
  // with the locale) without a new network request, while keeping whatever
  // was selected -- option values are always the Hebrew name, unaffected
  // by locale.
  function populateUnitSelect(data) {
    lastUnits = data;
    var previousValue = unitSelect.value;

    unitSelect.querySelectorAll("optgroup").forEach(function (group) {
      group.remove();
    });

    var byWork = {};
    var order = [];
    data.units.forEach(function (tr) {
      var work = localizedName(tr.workHe, tr.workEn);
      if (!byWork[work]) {
        byWork[work] = [];
        order.push(work);
      }
      byWork[work].push(tr);
    });
    order.forEach(function (work) {
      var group = document.createElement("optgroup");
      group.label = work;
      byWork[work].forEach(function (tr) {
        var option = document.createElement("option");
        option.value = tr.he;
        option.textContent = localizedName(tr.he, tr.en);
        group.appendChild(option);
      });
      unitSelect.appendChild(group);
    });

    unitSelect.value = previousValue;
    // A book with one part has nothing to choose between.
    unitField.hidden = data.units.length < 2;
  }

  function bookById(id) {
    if (!lastBooks) return null;
    for (var i = 0; i < lastBooks.length; i++) {
      if (lastBooks[i].id === id) return lastBooks[i];
    }
    return null;
  }

  // The footer credits whichever book is selected, from the license and
  // source the API reports for it. Until /api/books answers, the static text
  // for the default book stands.
  function renderFooterAttribution() {
    var node = document.getElementById("footer-attribution");
    var book = bookById(selectedBook);
    // While reading, each page carries its own credit; the search book's would mislead.
    if (!book || currentView !== "search") {
      node.innerHTML = t(locale, "footer.attributionHtml");
      return;
    }
    node.textContent = "";
    node.appendChild(document.createTextNode(localizedName(book.he, book.en) + ": "));
    node.appendChild(el("strong", null, book.textSource));
    node.appendChild(document.createTextNode(" — " + t(locale, "footer.attribution.from") + " "));
    if (/^https:\/\//.test(book.source)) {
      var link = el("a", null, "Sefaria");
      link.href = book.source;
      link.rel = "noopener noreferrer";
      link.target = "_blank";
      node.appendChild(link);
    } else {
      node.appendChild(document.createTextNode("Sefaria"));
    }
    var credit = ", " + book.license;
    if (book.otherLicenses.length) {
      credit += "; " + t(locale, "footer.otherLicenses", { licenses: book.otherLicenses.join(", ") });
    }
    node.appendChild(document.createTextNode(credit + "."));
  }

  // The picker only appears when there is a real choice, so a deployment
  // with a single book looks exactly as it did before books existed.
  function populateBookSelect() {
    bookSelect.textContent = "";
    var groups = {};
    lastBooks.forEach(function (book) {
      if (!groups[book.group.id]) {
        groups[book.group.id] = document.createElement("optgroup");
        groups[book.group.id].label = localizedName(book.group.he, book.group.en);
        bookSelect.appendChild(groups[book.group.id]);
      }
      var option = document.createElement("option");
      option.value = book.id;
      option.textContent = localizedName(book.he, book.en);
      groups[book.group.id].appendChild(option);
    });
    bookSelect.value = selectedBook;
    bookField.hidden = lastBooks.length < 2;
    renderFooterAttribution();
  }

  function onBooksLoaded(data) {
    lastBooks = data.books;
    bookDefault = data.default;
    if (!bookById(selectedBook)) selectedBook = bookDefault;
    populateBookSelect();
    syncSearchLang();
    // The unit list was requested before the book list was known; refetch
    // it if the stored choice turned out to be a different (or no longer
    // available) book.
    if ((unitsBook || bookDefault) !== selectedBook) loadUnits();
  }

  function loadUnits() {
    var requested = selectedBook;
    unitsBook = requested;
    var path = "/api/units" + (requested ? "?book=" + encodeURIComponent(requested) : "");
    var disarm = armWaking();
    apiFetch(path)
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (unitsBook !== requested) return; // a newer request has replaced this one
        populateUnitSelect(data);
      })
      .catch(function () { /* the filter just stays at "all units" */ })
      .then(disarm);
  }

  bookSelect.addEventListener("change", function () {
    selectedBook = bookSelect.value;
    saveBook(selectedBook);
    unitSelect.value = "";
    populateUnitSelect({ units: [] });
    syncSearchLang();
    renderFooterAttribution();
    loadUnits();
  });

  loadUnits();

  var disarmBooksWaking = armWaking();
  apiFetch("/api/books")
    .then(function (r) { return r.json(); })
    .then(onBooksLoaded)
    .catch(function () { /* no picker; the default book keeps working */ })
    .then(disarmBooksWaking);

  // --- A new version while the app stayed open ----------------------------------------------------------

  var RESUME_KEY = "helech-va-ruach:resume"; // sessionStorage: where the page was when it loaded itself again
  var GOOGLE_WINDOW_MS = 2 * 60 * 1000;

  // Something would be lost, or stopped in the middle, if the page were loaded again now.
  function pageInUse() {
    var focused = document.activeElement;
    return !!(document.querySelector("dialog[open]")
      || (focused && focused.matches("input, textarea, select"))
      || Date.now() - googleAskedAt < GOOGLE_WINDOW_MS
      || drive.state().phase === "syncing"
      || savingNow || savingSearch || offlineSaving || wakingRefs
      || (currentView === "read" && readerDay) // the calendar's day this page was opened for
      || searchAnswer || results.querySelector("input:checked")
      || (input.value.trim() && !lastSearchData));
  }

  function textOf(response) {
    if (!response.ok) throw new Error("not served");
    return response.text();
  }

  function watchForNewVersion() {
    if (!navigator.serviceWorker || !window.caches) return;
    var own = Array.from(document.querySelectorAll("script[src], link[rel=stylesheet]"), function (node) { return node.src || node.href; });
    var copy = window.FreshCopy.create({
      files: own.filter(function (address) { return address.indexOf(location.origin + "/") === 0 && address.indexOf("/_vercel/") === -1; }),
      saved: function (address) {
        return caches.match(address, { ignoreVary: true }).then(function (hit) { return hit ? hit.text() : null; }).catch(function () { return null; });
      },
      served: function (address) { return fetch(address, { cache: "no-cache" }).then(textOf); },
      busy: pageInUse,
      reload: function () {
        try {
          sessionStorage.setItem(RESUME_KEY, JSON.stringify({ place: location.href, view: currentView, top: window.scrollY }));
        } catch (err) {
          /* it opens at the line it remembers */
        }
        location.reload();
      },
      now: Date.now,
    });
    ["pointerdown", "keydown", "wheel", "touchstart"].forEach(function (name) {
      window.addEventListener(name, copy.touched, { capture: true, passive: true });
    });
    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState === "visible") copy.returned();
      else copy.left();
    });
  }
  window.addEventListener("load", watchForNewVersion);

  // After such a reload the same view is open, and the text stands where it stood. Returns that view.
  function resumePlace() {
    var kept = null;
    try {
      kept = JSON.parse(sessionStorage.getItem(RESUME_KEY));
      sessionStorage.removeItem(RESUME_KEY);
    } catch (err) {
      return null;
    }
    if (!kept || kept.place !== location.href) return null;
    var left = 50;
    var timer = setInterval(function () {
      window.scrollTo({ top: kept.top, behavior: "instant" });
      if (!--left) clearInterval(timer);
    }, 100);
    ["pointerdown", "keydown", "wheel", "touchstart"].forEach(function (name) {
      window.addEventListener(name, function () { clearInterval(timer); }, { capture: true, once: true, passive: true });
    });
    return kept.view;
  }

  // --- The short guide: offered once on the first visit, and again from the settings ---------------
  // What the lessons (static/guide-lessons.js, shared by the three apps) need to know about this one.

  // A result as it looks, for a visitor who has not searched yet.
  var GUIDE_RESULT = {
    query: "מודה אני",
    result: {
      book: "kitzur-shulchan-arukh", kind: "exact", unit: { he: "קיצור שלחן ערוך", en: "Kitzur Shulchan Arukh" }, ref: [1, 2],
      citation: "קיצור שלחן ערוך א:ב", citationEn: "Kitzur Shulchan Arukh 1:2",
      before: "ובעודו על משכבו יאמר", match: "מודה אני", after: "לפניך מלך חי וקים",
      fullParagraph: "ובעודו על משכבו יאמר, מודה אני לפניך מלך חי וקים שהחזרת בי נשמתי בחמלה, רבה אמונתך",
    },
  };

  function guideView(name) {
    var before = currentView;
    if (before === name) return function () {};
    if (name === "daily") openDaily(null, false);
    else showView(name, false);
    return function () { showView(before, false); };
  }

  function guideResult() {
    if (results.querySelector(".card")) return null; // the visitor's own
    var kept = Array.from(results.childNodes);
    var typed = input.value;
    input.value = GUIDE_RESULT.query;
    results.replaceChildren(resultCard(GUIDE_RESULT.result, GUIDE_RESULT.query, { isSelected: function () { return false; } }));
    return function () {
      input.value = typed;
      results.replaceChildren.apply(results, kept);
    };
  }

  // The lessons on the reader show a page of it: where the visitor left off, loaded out of sight when they came
  // to another part of the app. It is not a page they read, and a server that sleeps is not waited for.
  var GUIDE_WAIT_MS = 5000;

  function guidePage() {
    if (readerData) return Promise.resolve();
    bookmarks.arrive(false);
    var page = ensureReaderLibrary().then(function () {
      return openReaderPage(readerPosition || loadReaderPosition() || { book: readerBooks[0].id, unit: "", page: 1 }, false, null, true, true);
    }).catch(function () { /* its steps have less to show */ });
    return Promise.race([page, new Promise(function (resolve) { setTimeout(resolve, GUIDE_WAIT_MS); })]);
  }

  // The count of times as it looks once a page is marked; the marks themselves stay as they are.
  function guideTimes() {
    if (!readerTimesEl.hidden) return null; // the visitor's own
    readerDoneBtn.setAttribute("aria-pressed", "true");
    readerDoneLabel.textContent = t(locale, "reader.doneMarked");
    readerTimesEl.hidden = false;
    drawDoneTimes(2);
    return syncDoneButton;
  }

  // The visitor's own list; with nothing saved in it yet, a saved page to show for example. The next drawing of
  // the list, from what is really kept, drops it.
  function guideSaved() {
    readerSavedEl.open = true;
    var heading = t(locale, "reader.savedHeading");
    var first = readerSavedPanel.querySelector(".reader-saved-heading");
    if (!first || first.textContent !== heading) {
      if (!readerSavedPanel.querySelector(".reader-saved-row")) readerSavedPanel.textContent = "";
      var row = el("div", "reader-saved-row");
      var example = GUIDE_RESULT.result;
      row.appendChild(hebrewSpan("button", "reader-saved-open", (locale === "he" ? example.citation : example.citationEn) + " (" + t(locale, "guide.example") + ")"));
      row.appendChild(el("button", "reader-saved-remove", "✕"));
      readerSavedPanel.prepend(el("p", "reader-saved-heading", heading), row);
    }
    return function () {
      readerSavedEl.open = false;
      renderSavedList();
    };
  }

  // Nothing in it takes the focus, or a phone would open its keyboard under the guide.
  function guideWindow(dialog, open) {
    dialog.inert = true;
    open();
    return function () {
      dialog.close();
      dialog.inert = false;
    };
  }

  // The guide can be reached from the settings that the chat opened: the chat makes room for it, with what was
  // written in it, and comes back when the guide ends.
  var chatWaits = false;

  function putChatAway() {
    if (!chatDialog.open) return null;
    chatWaits = true;
    chatDialog.close();
    return function () {
      chatWaits = false;
      showChatDialog(true);
    };
  }

  window.GuideLessons.create({
    page: guidePage,
    putAway: putChatAway,
    view: guideView,
    showTimes: guideTimes,
    showResult: guideResult,
    showSaved: guideSaved,
    hasKey: function () { return savedKeyCount() > 0; },
    showDownloads: function () { return guideWindow(offlineDialog, openOfflineDialog); },
    showChat: function () {
      var unit = readerText.querySelector(READER_UNIT);
      return guideWindow(chatDialog, function () {
        if (chatWaits) showChatDialog(true); // a new chat would take the place of the one that waits
        else openFreeChat(unit ? aiPassage(unit) : "");
      });
    },
    storage: function () { return localStorage; },
    // "tour-seen" is from the first of these guides: who saw one is not asked again.
    keys: { seen: "helech-va-ruach:tour-seen", tried: "helech-va-ruach:guide-tried" },
    text: function (key, vars) { return t(locale, key, vars); },
    unitSelector: READER_UNIT,
    calendar: {
      view: "daily",
      day: function () { return dailyEl.querySelector(".reader-card"); },
      cycle: function () { return dailyCycleSelect; },
      reminder: document.getElementById("daily-reminder-card"),
    },
    install: {
      get hidden() { return ["inside", "installed"].indexOf(installOffer.state()) >= 0; },
      text: isIOS() ? "guide.install.ios" : "guide.install.generic",
    },
    menuPicture: readerMenu.picture,
    noteLabel: "reader.noteLabel",
    // Not a link to a page, nor a way back from Az Kavanu.
    atHome: function () { return (!location.hash || location.hash === "#") && !location.search; },
  });

  applyStaticTranslations();

  var disarmHealthWaking = armWaking();

  // --- Saving for use with no network: the settings and the reader ----------------
  // Nothing is saved without the visitor's tap. The settings list every book by its group, each on
  // a row with its own choices and their sizes: the book, its English where there is one, and the
  // commentaries on it where there are any. The ones ticked are saved by one button. The reader's
  // "save on this device" opens the same choices for the book it shows. The first visit points to
  // the settings once.
  var OFFLINE_OFFER_KEY = "helech-va-ruach:offline-offer";
  var OFFLINE_SIZES_FILE = "/offline/sizes.json";
  var OFFLINE_KINDS = ["text", "english", "commentaries"];
  var offlineSection = document.getElementById("offline-section");
  var offlineUsed = document.getElementById("offline-used");
  var offlineDeleteAll = document.getElementById("offline-delete-all");
  var offlineDeleteStatus = document.getElementById("offline-delete-status");
  var offlineOffer = document.getElementById("offline-offer");
  var offlineProgress = document.getElementById("offline-progress");
  var offlineDialog = document.getElementById("offline-dialog");
  var offlineDialogProgress = document.getElementById("offline-dialog-progress");
  var readerOfflineBtn = document.getElementById("reader-offline");
  var offlineLibrary = null; // GET /api/library, once loaded
  var offlineSizes = null; // static/offline/sizes.json (scripts/build_offline_sizes.py), once loaded
  var offlineDialogBook = null; // the reader's book while its window is open

  function offlineJson(path) {
    return networkFetch(path, {}).then(function (response) {
      if (!response.ok) throw new Error(path + " " + response.status);
      return response.json();
    });
  }

  function loadOfflineLibrary() {
    if (offlineLibrary) return Promise.resolve(offlineLibrary);
    return offlineJson("/api/library").then(function (library) { offlineLibrary = library; return library; });
  }

  function loadOfflineSizes() {
    if (offlineSizes) return Promise.resolve(offlineSizes);
    return fetch(OFFLINE_SIZES_FILE).then(function (response) {
      if (!response.ok) throw new Error("sizes " + response.status);
      return response.json();
    }).then(function (sizes) { offlineSizes = sizes; return sizes; });
  }

  function aboutSize(bytes) {
    return bytes ? t(locale, "offline.about", { size: OfflineStore.formatMb(bytes) }) : "";
  }

  function offlineBookLabel(book) {
    return locale === "he" ? book.he : book.en || book.he;
  }

  // A choice is a unit: "<kind>|<book id>", the kind being text, english or commentaries.
  function offlineUnit(kind, bookId) { return kind + "|" + bookId; }

  // A book's pages, unit by unit, as the reader asks for them.
  function offlinePagePaths(bookId, units) {
    var paths = [];
    units.units.forEach(function (unit) {
      unit.pages.forEach(function (page) {
        paths.push("/api/read?" + new URLSearchParams({ book: bookId, unit: unit.he, page: String(page) }));
      });
    });
    return paths;
  }

  // Save one choice for one book. The commentaries need the pages first, which say which
  // commentaries each page has; they are kept with them, and a page already saved is not asked again.
  function saveOfflinePart(id, onProgress) {
    var cut = id.indexOf("|");
    var kind = id.slice(0, cut);
    var bookId = id.slice(cut + 1);
    var unitsPath = "/api/read/units?book=" + encodeURIComponent(bookId);
    return offlineJson(unitsPath).then(function (units) {
      var pages = offlinePagePaths(bookId, units);
      var head = ["/api/library", unitsPath];
      if (kind === "text") return offlineStore.save(id, head.concat(pages), { onProgress: onProgress, reuse: true });
      if (kind === "english") {
        return offlineStore.save(id, head.concat(pages.map(function (path) { return path.replace("/api/read?", "/api/read/translation?"); })), { onProgress: onProgress, reuse: true });
      }
      return offlineStore.save(id, head.concat(pages), { onProgress: onProgress, reuse: true }).then(function () {
        return Promise.all(pages.map(function (path) {
          return offlineStore.answer(path).then(function (hit) { return hit ? hit.json() : null; });
        }));
      }).then(function (answers) {
        var extra = [];
        answers.forEach(function (page, i) {
          if (!page) return;
          var params = new URL(pages[i], location.href).searchParams;
          (page.commentaries || []).forEach(function (commentary) {
            params.set("commentary", commentary.id);
            extra.push("/api/read/commentary?" + params.toString());
          });
        });
        return offlineStore.save(id, head.concat(pages, extra), { onProgress: onProgress, reuse: true });
      });
    });
  }

  function deleteOfflinePart(id) {
    return offlineStore.remove(id).then(refreshOfflineSettings);
  }

  // The browser goes on counting what was removed until the page is opened again, so from a removal on
  // the size is not shown.
  var offlineUsedStale = false;

  function renderOfflineUsed() {
    if (offlineUsedStale) return;
    offlineStore.used().then(function (bytes) {
      if (bytes === null) return;
      offlineUsed.hidden = false;
      offlineUsed.textContent = t(locale, "offline.used", { size: OfflineStore.formatMb(bytes) });
    });
  }

  var offlineSaving = 0; // downloads the visitor asked for that have not ended yet

  // Save what was ticked, one after another, with the progress shown under the button.
  function runOfflineSave(items, progress) {
    offlineSaving++;
    offlineDeleteStatus.hidden = true;
    offlineSettingsChooser.busy(true);
    offlineDialogChooser.busy(true);
    progress.hidden = false;
    var queue = items.map(function (item) {
      return { id: item.id, label: item.label, save: function (onProgress) { return saveOfflinePart(item.id, onProgress); } };
    });
    return OfflineStore.saveEach(queue, function (i, count, item, done, total) {
      progress.textContent = t(locale, "offline.savingEach", { name: item.label, n: i + 1, count: count })
        + (total ? " " + Math.round((done / total) * 100) + "%" : "");
    }).then(function (result) {
      offlineSaving--;
      offlineSettingsChooser.busy(false);
      offlineDialogChooser.busy(false);
      progress.textContent = result.failed
        ? t(locale, "offline.savedSome", { saved: result.saved, count: queue.length })
        : t(locale, "offline.savedEach", { count: result.saved });
      return refreshOfflineSettings();
    });
  }

  // A download tapped on a connection the browser names and that is not Wi-Fi asks first. Where
  // the browser doesn't tell (most but Chrome on Android), it goes ahead. Rejects on "cancel".
  function confirmWithoutWifi(items) {
    var type = OfflineStore.connectionType();
    if (!type || type === "unknown" || type === "none" || OfflineStore.onWifi()) return Promise.resolve();
    var dialog = document.getElementById("offline-wifi-confirm");
    var bytes = items.reduce(function (sum, item) { return sum + (item.bytes || 0); }, 0);
    document.getElementById("offline-wifi-confirm-text").textContent = t(locale, "offline.noWifiConfirm", { size: OfflineStore.formatMb(bytes) });
    return new Promise(function (resolve, reject) {
      function answer(yes) {
        dialog.querySelector("#offline-wifi-confirm-yes").onclick = null;
        dialog.querySelector("#offline-wifi-confirm-no").onclick = null;
        if (dialog.close) dialog.close(); else dialog.removeAttribute("open");
        if (yes) resolve(); else reject(new Error("cancelled"));
      }
      dialog.querySelector("#offline-wifi-confirm-yes").onclick = function () { answer(true); };
      dialog.querySelector("#offline-wifi-confirm-no").onclick = function () { answer(false); };
      dialog.oncancel = function (event) { event.preventDefault(); answer(false); };
      if (dialog.showModal) dialog.showModal(); else dialog.setAttribute("open", "");
    });
  }

  function offlineChooser(prefix, progress) {
    return OfflineStore.chooser({
      summary: document.getElementById(prefix + "-selected"),
      button: document.getElementById(prefix + "-save"),
      text: function (key, vars) { return t(locale, key, vars); },
      format: function (bytes) { return aboutSize(bytes) || OfflineStore.formatMb(0); },
      formatSaved: OfflineStore.formatMb,
      onSave: function (items) {
        return confirmWithoutWifi(items).then(function () { return runOfflineSave(items, progress); });
      },
      onDelete: deleteOfflinePart,
    });
  }
  var offlineSettingsChooser = window.OfflineStore && offlineChooser("offline", offlineProgress);
  var offlineDialogChooser = window.OfflineStore && offlineChooser("offline-dialog", offlineDialogProgress);

  // One book's choices: the book itself, then its English and its commentaries where there are any.
  function offlineBookChoices(units, book) {
    var sized = (offlineSizes && offlineSizes.books[book.id]) || { text: 0 };
    return OFFLINE_KINDS.filter(function (kind) { return kind === "text" || sized[kind]; }).map(function (kind) {
      var id = offlineUnit(kind, book.id);
      var saved = units[id];
      return { id: id, label: t(locale, "offline.kind." + kind), bytes: sized[kind] || 0, saved: saved ? saved.bytes : null };
    });
  }

  // The settings: one list for each group, opened on a tap, each book on a row of its own.
  function renderOfflineSettings(units) {
    var groups = document.getElementById("offline-groups");
    if (!offlineLibrary) return;
    var byGroup = [];
    var index = {};
    offlineLibrary.books.forEach(function (book) {
      var key = book.group ? book.group.id : "";
      if (index[key] === undefined) {
        index[key] = byGroup.length;
        byGroup.push({ name: book.group ? (locale === "he" ? book.group.he : book.group.en) : "", books: [] });
      }
      byGroup[index[key]].books.push(book);
    });
    if (groups.children.length !== byGroup.length) {
      groups.textContent = "";
      byGroup.forEach(function () {
        var details = el("details", "settings-fold");
        var row = details.appendChild(el("summary", "settings-row"));
        row.appendChild(el("span", "settings-words"));
        details.appendChild(el("div", "settings-inside")).appendChild(el("ul", "offline-books"));
        groups.appendChild(details);
      });
    }
    byGroup.forEach(function (group, i) {
      var details = groups.children[i];
      details.querySelector(".settings-words").textContent = group.name + " (" + group.books.length + ")";
      offlineSettingsChooser.render(details.querySelector("ul"), group.books.map(function (book) {
        return { name: offlineBookLabel(book), parts: offlineBookChoices(units, book) };
      }));
    });
  }

  // The reader's window: the same choices for the book it shows.
  function renderOfflineDialog(units) {
    if (!offlineDialogBook) return;
    document.getElementById("offline-dialog-title").textContent = t(locale, "offline.dialogTitle", { name: offlineBookLabel(offlineDialogBook) });
    offlineDialogChooser.render(document.getElementById("offline-dialog-parts"), offlineBookChoices(units, offlineDialogBook).map(function (choice) {
      return { name: choice.label, parts: [choice] };
    }));
  }

  var offlineSearchSection = document.getElementById("offline-search");
  var offlineSearchProgress = document.getElementById("offline-search-progress");
  var offlineSearchChooser = window.OfflineStore && OfflineStore.chooser({
    summary: document.getElementById("offline-search-selected"),
    button: document.getElementById("offline-search-save"),
    text: function (key, vars) { return t(locale, key, vars); },
    format: OfflineStore.formatMb,
    formatSaved: OfflineStore.formatMb,
    onSave: function (items) {
      return confirmWithoutWifi(items).then(function () { return saveSearchBooks(items); });
    },
    onDelete: function (id) {
      return loadSavedSearch().then(function (search) { return search.remove(id); }).then(refreshOfflineSettings);
    },
  });

  function searchBookName(id) { return t(locale, "offline.searchBook." + id); }

  function saveSearchBooks(items) {
    offlineSaving++;
    offlineSearchChooser.busy(true);
    offlineSearchProgress.hidden = false;
    var queue = items.map(function (item) {
      return { id: item.id, label: item.label, save: function () { return loadSavedSearch().then(function (search) { return search.save(item.id); }); } };
    });
    return OfflineStore.saveEach(queue, function (i, count, item) {
      offlineSearchProgress.textContent = t(locale, "offline.savingEach", { name: item.label, n: i + 1, count: count });
    }).then(function (result) {
      offlineSaving--;
      offlineSearchChooser.busy(false);
      offlineSearchProgress.textContent = result.failed
        ? t(locale, "offline.savedSome", { saved: result.saved, count: queue.length })
        : t(locale, "offline.savedEach", { count: result.saved });
      return refreshOfflineSettings();
    });
  }

  function renderOfflineSearch() {
    if (!canSaveSearch) return Promise.resolve();
    return loadSavedSearch().then(function (search) {
      return search.saved().then(function (saved) {
        offlineSearchSection.hidden = false;
        offlineSearchChooser.render(document.getElementById("offline-search-parts"), Object.keys(search.sizes).map(function (id) {
          var name = searchBookName(id);
          var bytes = search.sizes[id];
          return { name: name, parts: [{ id: id, label: name, bytes: bytes, saved: saved.indexOf(id) === -1 ? null : bytes }] };
        }));
      });
    }).catch(function () { /* the group stays hidden */ });
  }

  function refreshOfflineSettings() {
    renderOfflineUsed();
    renderOfflineSearch();
    return Promise.all([
      offlineStore.units(),
      loadOfflineSizes().catch(function () { return null; }),
      loadOfflineLibrary().catch(function () { return null; }),
    ]).then(function (loaded) {
      renderOfflineSettings(loaded[0]);
      renderOfflineDialog(loaded[0]);
      document.getElementById("offline-keep-ahead-hint").textContent = (offlineSizes ? aboutSize(offlineSizes.ahead) + ". " : "")
        + t(locale, "offline.keepAheadHint");
    });
  }

  function openOfflineDialog() {
    if (!readerData || !readerData.book) return;
    offlineDialogBook = readerData.book;
    offlineDialogProgress.hidden = true;
    offlineDialogChooser.clear();
    refreshOfflineSettings();
    if (offlineDialog.showModal) offlineDialog.showModal();
    else offlineDialog.setAttribute("open", "");
  }

  function closeOfflineDialog() {
    offlineDialogBook = null;
    if (offlineDialog.close) offlineDialog.close();
    else offlineDialog.removeAttribute("open");
  }

  // Once, a bar points to the settings; answered or not, it is never shown again. Not on the day of the
  // first visit, which has the guide to offer: that day's date is kept until then.
  function maybeOfferOffline() {
    var today = new Date().toDateString();
    var kept = localStorage.getItem(OFFLINE_OFFER_KEY);
    if (!kept) localStorage.setItem(OFFLINE_OFFER_KEY, today);
    if (!navigator.onLine || !kept || kept === today || kept === "done") return;
    localStorage.setItem(OFFLINE_OFFER_KEY, "done");
    offlineStore.units().then(function (units) {
      if (!Object.keys(units).length) offlineOffer.hidden = false;
    });
  }

  if (offlineStore && offlineStore.supported) {
    offlineSection.hidden = false;
    readerOfflineBtn.hidden = false;
    refreshOfflineSettings();
    readerOfflineBtn.addEventListener("click", openOfflineDialog);
    document.getElementById("offline-dialog-close").addEventListener("click", closeOfflineDialog);
    offlineDialog.addEventListener("close", function () { offlineDialogBook = null; });
    window.addEventListener(LOCALE_CHANGED_EVENT, refreshOfflineSettings);
    var showOfflineDeleted = function () {
      offlineUsedStale = true;
      offlineUsed.hidden = true;
      offlineProgress.hidden = true;
      offlineDeleteStatus.hidden = false;
      offlineDeleteStatus.textContent = t(locale, "offline.deleted");
      return refreshOfflineSettings();
    };
    offlineDeleteAll.addEventListener("click", function () {
      if (!window.confirm(t(locale, "offline.deleteConfirm"))) return;
      Promise.all([
        offlineStore.removeAll(),
        canSaveSearch ? loadSavedSearch().then(function (search) { return search.removeAll(); }) : null,
      ]).then(showOfflineDeleted);
    });
    document.getElementById("offline-offer-open").addEventListener("click", function () {
      offlineOffer.hidden = true;
      localStorage.setItem(OFFLINE_OFFER_KEY, "done");
      openAiSettings();
      offlineSection.scrollIntoView({ block: "start" });
    });
    document.getElementById("offline-offer-later").addEventListener("click", function () {
      offlineOffer.hidden = true;
      localStorage.setItem(OFFLINE_OFFER_KEY, "done");
    });
    try { maybeOfferOffline(); } catch (err) { /* no localStorage: no offer */ }
  }

  apiFetch("/api/health")
    .catch(function () {})
    .then(disarmHealthWaking);

  // Once the page has settled, keep the days ahead ready on the device.
  // The coming days are kept ready only when the visitor turns it on in the settings
  // ("helech-va-ruach:keep-ahead"), because it downloads without a tap each time the page opens,
  // and by default only on Wi-Fi ("helech-va-ruach:keep-ahead-wifi"), where the browser can tell.
  if (window.OfflineStore) {
    var keepAheadSetting = OfflineStore.keepAheadSetting({
      key: "helech-va-ruach:keep-ahead",
      toggle: document.getElementById("offline-keep-ahead"),
      wifi: document.getElementById("offline-keep-ahead-wifi"),
      note: document.getElementById("offline-wifi-note"),
      text: function (key) { return t(locale, key); },
      run: function () { keepAheadReady(0); },
    });
    window.addEventListener(LOCALE_CHANGED_EVENT, keepAheadSetting.sync);
  }

  var resumed = resumePlace();
  var initialPosition = readerPositionFromHash();
  var initialDay = dailyPositionFromHash();
  var initial = fromHash();
  if (initialPosition) {
    // A tab opened again has its page in the address: it goes back to the line too.
    bookmarks.arrive();
    openReader(initialPosition, false);
  } else if (initialDay) openDaily(initialDay, false);
  else if (initial) runSearch(initial, false);
  // No link and no search: open where the visitor left off, from the copy on this device.
  else if (resumed !== "search" && loadReaderPosition()) {
    bookmarks.arrive();
    if (!openBookmarkFromAfar()) openReader(null, false);
  }
})();
