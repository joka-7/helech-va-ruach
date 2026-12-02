/*
 * Helech va-Ruach — translations.
 *
 * Everything here is UI chrome: labels, buttons, headings, messages. The
 * texts themselves -- the KWIC context, the expanded paragraph, and the
 * citation (e.g. "ברכות ה.") -- is never translated; it stays in the
 * original Hebrew/Aramaic in every locale, the same way פסוק לשם never
 * translates a verse or its reference. A search query is Hebrew input by
 * definition (the API rejects anything else), so the example chips and the
 * placeholder's example text stay Hebrew too, in every locale, for the same
 * reason פסוק לשם's name chips do.
 *
 * Unit and work names *do* switch with the locale, using the English
 * names already carried on every match and in /api/units -- but only
 * for Hebrew/English. There is no third set of French unit names to
 * fetch or invent, so the French UI falls back to the English name rather
 * than leave it in Hebrew alone; app.js's unitName()/workName()
 * helpers are what apply that fallback.
 *
 * Loaded before app.js, which owns the interpolation and DOM wiring; this
 * file only holds data and locale-formatting helpers.
 */

var I18N = (function () {
  "use strict";

  var STRINGS = {
    he: {
      "meta.description": "חיפוש בהלכה, במוסר ובמחשבת ישראל: מילים, ביטויים ומשפטים עם הקשר מתכוונן.",
      "doc.title": "הלך ורוח — חיפוש בהלכה, מוסר ומחשבת ישראל",

      "header.title": "הלך ורוח",
      // A literal newline: .subtitle renders it with white-space: pre-line
      // to force the break here rather than wherever the viewport happens
      // to wrap the text.
      "header.subtitle": "חיפוש בהלכה, במוסר ובמחשבת ישראל\nמילים, ביטויים ומשפטים — עם הקשר",

      "settings.button": "הגדרות",
      "settings.heading": "הגדרות",
      "settings.close": "סגירה",
      "settings.languageHeading": "שפה",
      "settings.appsHeading": "האפליקציות שלי",
      "apps.shasRadar.name": "ש״ס רדאר",
      "apps.shasRadar.desc": "חיפוש ולימוד בש״ס",
      "apps.otVaOt.name": "אות ואות",
      "apps.otVaOt.desc": "חיפוש ולימוד בתנ״ך",
      "apps.helechVaRuach.name": "הלך ורוח",
      "apps.helechVaRuach.desc": "חיפוש ולימוד בהלכה, מוסר, חסידות ומחשבת ישראל",
      "apps.kachMispar.name": "קח מספר",
      "apps.kachMispar.desc": "מספרים על ישראל לפי יישוב: בחירות, מפקד 2022, אוכלוסייה, שמות וכלכלה",
      "apps.azKavanu.name": "אז קבענו",
      "apps.azKavanu.desc": "מעקב ותזמון לימוד",
      "apps.hub.name": "כל האפליקציות",
      "apps.hub.desc": "מה כל אפליקציה עושה, עם לינק לכולן",
      "settings.linksHeading": "קישורים",

      "search.label": "מילה בודדת, מילים ברצף או מופרדות בפסיק",
      "search.placeholder": "לדוגמה: {example}",
      "search.button": "חיפוש",
      "search.clearAriaLabel": "ניקוי החיפוש",

      "stepper.before": "מילים לפני",
      "stepper.after": "מילים אחרי",
      "stepper.less": "פחות",
      "stepper.more": "יותר",

      "unit.label": "חלק (אופציונלי)",
      "unit.all": "כל הספר",
      "book.label": "ספר",
      "view.ariaLabel": "תצוגה",
      "view.search": "חיפוש",
      "view.read": "לימוד",
      "reader.book": "ספר",
      "reader.unit": "חלק",
      "reader.page": "פרק",
      "reader.previous": "הקודם",
      "daily.stats": "{days} בלוח הזה · רצף נוכחי {streak} · הרצף הארוך ביותר {best}",
      "daily.learnedDays": { one: "נלמד יום אחד", two: "נלמדו יומיים", other: "נלמדו {n} ימים" },
      "reader.save": "שמירה",
      "reader.saved": "שמור ✓",
      "reader.noteLabel": "הערה",
      "reader.noteHint": "כתבו כאן הערה לדף הזה. היא נשמרת בדפדפן הזה בלבד.",
      "reader.noteAdd": "+ הוספת הערה",
      "reader.noteRemove": "מחיקת ההערה",
      "reader.noteMore": "ועוד {n}",
      "reader.notesDeleteAll": "למחוק את כל {n} ההערות על הדף הזה?",
      "reader.notesHeading": "הערות",
      "reader.download": "הורדה",
      "reader.downloadFailed": "ההורדה נכשלה",
      "reader.savedList": "שמורים",
      "reader.delete": "מחיקה",
      "reader.done": "סימון כנלמד",
      "reader.doneMarked": "נלמד ✓",
      "reader.saveFailed": "השמירה נכשלה",
      "reader.noSaved": "עוד לא שמרת דבר",
      "settings.savedHeading": "דפים שמורים",
      "settings.savedLimit": "כמה דפים לשמור",
      "settings.savedHelp": "כשיש יותר, הדף השמור הישן ביותר נמחק. השמורים נשמרים במכשיר הזה בלבד.",
      "reader.savedCount": "השמורים שלי ({count} מתוך {limit})",
      "reader.groups": "תחומי לימוד",
      "period.sages": "תקופת חז״ל",
      "period.geonim": "גאונים (עד שנת 1000)",
      "period.rishonim": "ראשונים (1000–1500)",
      "period.achronim": "אחרונים (1500–1800)",
      "period.modern": "המאות ה-19 וה-20 (1800–1950)",
      "period.contemporary": "דורנו (מ-1950)",
      "tour.open": "סיור באפליקציה",
      "tour.title": "מה יש באפליקציה",
      "tour.close": "סגירה",
      "tour.prev": "הקודם",
      "tour.next": "הבא",
      "tour.step": "{n} מתוך {total}",
      "tour.slide1": "חיפוש בספרי הלכה, מוסר, מחשבה וחסידות: מילים בקרבה זו לזו, עם ההקשר ומקור הספר.",
      "tour.slide2": "לימוד לפי תחום, ספר ופרק, עם פרשנויות, שמירה, הערות, הורדה וסימון כנלמד.",
      "tour.slide3": "לימוד יומי: לוח חודשי לכל מחזור, כמו הרמב״ם היומי, החפץ חיים ושמירת הלשון.",
      "tour.slide4": "רשימת הספרים: הנפוצים בראש, לפי תקופה או לפי מחבר, וחיפוש ספר לפי שמו או שם המחבר.",
      "reader.viewTopic": "לפי תקופה",
      "reader.viewAuthor": "לפי מחבר",
      "reader.bookView": "תצוגה",
      "reader.authorUnknown": "מחבר לא ידוע",
      "period.core": "הספרים הנפוצים",
      "reader.bookFilter": "חיפוש ספר",
      "reader.noBook": "לא נמצא ספר",
      "period.other": "ללא תקופה",
      "reader.group.halakha": "הלכה",
      "reader.group.mussar": "מוסר",
      "reader.group.machshava": "מחשבת ישראל",
      "reader.group.chasidut": "חסידות",
      "reader.searchLabel": "חיפוש בספר",
      "reader.searchPlaceholder": "חפשו בספר זה",
      "reader.searchButton": "חיפוש",
      "reader.searchNone": "לא נמצא בספר זה",
      "reader.scope": "היקף החיפוש",
      "reader.scopeBook": "בספר זה",
      "reader.scopeAll": "בכל הספרים",
      "reader.searchPending": { one: "עוד ספר אחד נטען — נסו שוב בעוד דקה", two: "עוד שני ספרים נטענים — נסו שוב בעוד דקה", other: "עוד {n} ספרים נטענים — נסו שוב בעוד דקה" },
      "reader.searchAgain": "חיפוש חוזר",
      "reader.searchMore": "הצג עוד",
      "reader.searchError": "החיפוש נכשל",
      "reader.next": "הבא",
      "reader.credit": "הנוסח: {source} · רישיון {license}",
      "reader.commentaries": "פרשנויות",
      "reader.unaligned": "הערות שאינן מתיישרות עם הסעיפים בעמוד זה:",
      "reader.commentaryError": "לא ניתן לטעון פרשנות",
      "reader.commentaryCredit": "{name}: {source} · רישיון {license}",
      "view.daily": "לימוד יומי",
      "daily.cycle": "לוח",
      "daily.today": "היום",
      "daily.calKind": "לוח",
      "daily.calGregorian": "לועזי",
      "daily.calHebrew": "עברי",
      "daily.calPrevious": "החודש הקודם",
      "daily.calNext": "החודש הבא",
      "daily.markLearned": "למדתי",
      "daily.learnedYes": "למדתי ✓",
      "daily.kavanuDone": "סיימתי · חזרה לאז קבענו",
      "daily.noReading": "אין קריאה",
      "daily.open": "פתח בקורא",
      "daily.sefaria": "ב-Sefaria",
      "daily.unavailable": "הפרק הזה אינו בנוסח שלנו",
      "daily.none": "אין קריאה בלוח הזה בתאריך זה",
      "daily.range": "קריאות בלוח הזה: {first} עד {last}",

      "howItWorks.title": "איך זה עובד?",
      "howItWorks.p1": "מילה בודדת — נמצאת גם עם אותיות שימוש בתחילתה (ד/ל/ו/כ/ב וכו׳), כגון שחיפוש \"שבת\" מוצא גם \"בשבת\" ו\"לשבת\".",
      "howItWorks.p2": "כמה מילים ברצף (ללא פסיק) — נמצא ברצף הזה, כולל כשלמילה הראשונה יש אות שימוש בתחילתה.",
      "howItWorks.p3": "פסיק מפריד בין כמה מונחים נפרדים לחיפוש (עד 5 בבת אחת).",

      "examples.ariaLabel": "דוגמאות",

      "install.button": "התקנה",
      "install.helpHeading": "איך להתקין",
      "install.iosStep1": "הקישו על כפתור השיתוף ⬆️ בסרגל הכלים",
      "install.iosStep2": "גללו ובחרו ״הוסף למסך הבית״",
      "install.genericStep1": "פתחו את תפריט הדפדפן (⋮ או ≡)",
      "install.genericStep2": "בחרו ״התקנת אפליקציה״ או ״הוספה למסך הבית״",

      "waking.message": "מעיר את השרת… בפעם הראשונה אחרי זמן מנוחה זה עלול לקחת כדקה.",

      "result.empty.title": 'לא נמצאו תוצאות עבור "{query}"',
      "result.empty.body": "נסו מילה אחרת, או בדקו את האיות.",
      "result.showingOf": "מציג {shown} מתוך {totalPhrase}",
      "result.total": { one: "תוצאה אחת", two: "שתי תוצאות", other: "{n} תוצאות" },
      "result.showFullParagraph": "הצג קטע מלא",
      "matchKind.exact": "התאמה מדויקת",
      "matchKind.withPrefix": "עם אות שימוש",
      "matchKind.exactTag": "{n} מדויק",
      "matchKind.withPrefixTag": "{n} עם אות שימוש",
      "openInSefaria": "ספריא ↗",

      "copy.button": "העתקה",
      "copy.done": "✓ הועתק",
      "copy.toastCopied": "הציטוט הועתק",
      "copy.toastFailed": "ההעתקה נכשלה",
      "share.button": "שיתוף",

      "more.button": "הצג עוד {n}",
      "more.loading": "טוען…",
      "more.error": "שגיאה בטעינה — נסו שוב",

      "connections.button": "מצא קשר בין התוצאות עם AI",
      "connections.answerLabel": "תשובת ה-AI:",
      "connections.loading": "מחפש קשר…",
      "connections.settingsLink": "⚙ הגדרות AI",
      "connections.orExternal": "או שאלו AI חיצוני ↗",
      "connections.error.generic": "לא ניתן היה למצוא קשר כרגע",
      "connections.error.code.no_credential": "אין מפתח AI זמין",
      "connections.error.code.own_key_failed": "המפתח שהגדרתם לא עבד — בדקו אותו בהגדרות ה-AI.",
      "connections.error.tryOwnKey": "פתחו את הגדרות ה-AI כדי להוסיף מפתח משלכם, או שאלו AI חיצוני:",
      "connections.noProvider.askFavorite": "שאלו את {favorite} ↗",
      "connections.noProvider.otherProvider": "ספק AI אחר?",
      "connections.selectHint": "סמנו לפחות שתי תוצאות כדי למצוא קשר ביניהן",
      "connections.selectHintOneMore": "סמנו עוד תוצאה אחת לפחות",
      "connections.selectedCount": { one: "תוצאה אחת מסומנת", two: "שתי תוצאות מסומנות", other: "{n} תוצאות מסומנות" },
      "connections.selectForAi": "שלחו ל-AI",
      "connections.selectionCapToast": "אפשר לסמן עד {n} תוצאות בכל פעם",

      "chat.continueButton": "המשיכו לשוחח עם ה-AI",
      "chat.heading": "שיחה עם ה-AI",
      "chat.placeholder": "שאלו שאלת המשך…",
      "chat.send": "שליחה",
      "chat.thinking": "חושב…",
      "chat.error.generic": "לא ניתן היה לשלוח את ההודעה כרגע",

      "aiSettings.openButton": "⚙ הגדרות AI",
      "aiSettings.heading": "הגדרות AI",
      "aiSettings.close": "סגירה",
      "aiSettings.description": "\"מצא קשר בין התוצאות\" נעזר במודל שפה (AI) עם מפתח אישי משלכם — חינמי אצל כמה מהספקים. בלי מפתח אפשר לשאול AI חיצוני (ChatGPT, Claude ועוד) בלחיצה.",
      "aiSettings.trustNote": "מפתח שתוסיפו נשמר רק בדפדפן שלכם (localStorage), והדפדפן שולח אותו ישירות לספק שבחרתם — הוא לא נשלח לשרת של האפליקציה בכלל.",
      "aiSettings.localModels": "מודל מקומי (Ollama) עובד גם כאן — הדפדפן שלכם פונה אליו ישירות. צריך להפעיל את Ollama עם OLLAMA_ORIGINS שמתיר את האתר הזה.",

      "external.copiedToast": "השאלה הועתקה — הדביקו אותה בצ'אט שנפתח",
      "external.questionIntro": "הנה תוצאות חיפוש מתוך ספרי הלכה, מוסר ומחשבת ישראל. מה מחבר ביניהן?",
      "external.googleAiMode": "מצב AI של גוגל",

      "error.title": "שגיאה",
      "error.generic": "החיפוש נכשל",
      "error.code.empty": "יש להזין מילה, שם או ביטוי לחיפוש",
      "error.code.too_many": "אפשר לחפש עד 5 מונחים בבת אחת",
      "error.code.invalid_query": "יש להזין טקסט באותיות עבריות",
      "error.code.unknown_book": "הספר המבוקש אינו קיים",
      "footer.attributionHtml":
        "הטקסטים מתוך <a href=\"https://github.com/Sefaria/Sefaria-Export\" rel=\"noopener noreferrer\" target=\"_blank\">Sefaria</a>; הרישיון של כל ספר מצוין לצידו.",
      "footer.otherLicenses": "חלקים מסוימים ברישיון: {licenses}",
      "footer.credit": "נבנה על ידי joka-7",
      "footer.attribution.from": "מתוך",
      "footer.link.github": "GitHub",
      "footer.link.site": "אתר",
      "footer.link.repo": "קוד",
      "footer.link.privacy": "פרטיות",
      "footer.link.email": "אימייל",
      "footer.link.feedback": "משוב",
    },

    en: {
      "meta.description": "Search halakhah, mussar and Jewish thought: find words, names, and phrases with adjustable context.",
      "doc.title": "Helech va-Ruach — Search Halakhah, Mussar & Jewish Thought",

      "header.title": "Helech va-Ruach",
      "header.subtitle": "Search halakhah, mussar and Jewish thought\nwords, names, and phrases — with context",

      "settings.button": "Settings",
      "settings.heading": "Settings",
      "settings.close": "Close",
      "settings.languageHeading": "Language",
      "settings.appsHeading": "My apps",
      "apps.shasRadar.name": "Shas Radar",
      "apps.shasRadar.desc": "Search and study in the Talmud",
      "apps.otVaOt.name": "Ot va-Ot",
      "apps.otVaOt.desc": "Search and study in Tanakh",
      "apps.helechVaRuach.name": "Helech va-Ruach",
      "apps.helechVaRuach.desc": "Search and study in halacha, mussar, Hasidut and Jewish thought",
      "apps.kachMispar.name": "KachMispar",
      "apps.kachMispar.desc": "Numbers about Israel, by locality: elections, the 2022 census, population, names and economy",
      "apps.azKavanu.name": "Az Kavanu",
      "apps.azKavanu.desc": "Study tracking and scheduling",
      "apps.hub.name": "All the apps",
      "apps.hub.desc": "What each app does, with a link to every one",
      "settings.linksHeading": "Links",

      "search.label": "Word, name, phrase, or several separated by a comma",
      "search.placeholder": "e.g. {example}",
      "search.button": "Search",
      "search.clearAriaLabel": "Clear search",

      "stepper.before": "Words before",
      "stepper.after": "Words after",
      "stepper.less": "Less",
      "stepper.more": "More",

      "unit.label": "Part (optional)",
      "unit.all": "Whole book",
      "book.label": "Book",
      "view.ariaLabel": "View",
      "view.search": "Search",
      "view.read": "Study",
      "reader.book": "Book",
      "reader.unit": "Part",
      "reader.page": "Chapter",
      "reader.previous": "Previous",
      "daily.stats": "{days} learned in this cycle · current streak {streak} · longest {best}",
      "daily.learnedDays": { one: "1 day", other: "{n} days" },
      "reader.save": "Save",
      "reader.saved": "Saved ✓",
      "reader.noteLabel": "Note",
      "reader.noteHint": "Write a note on this page. It is kept in this browser only.",
      "reader.noteAdd": "+ Add a note",
      "reader.noteRemove": "Delete this note",
      "reader.noteMore": "and {n} more",
      "reader.notesDeleteAll": "Delete all {n} notes on this page?",
      "reader.notesHeading": "Notes",
      "reader.download": "Download",
      "reader.downloadFailed": "Download failed",
      "reader.savedList": "Saved",
      "reader.delete": "Delete",
      "reader.done": "Mark as learned",
      "reader.doneMarked": "Learned ✓",
      "reader.saveFailed": "Couldn't save",
      "reader.noSaved": "Nothing saved yet",
      "settings.savedHeading": "Saved pages",
      "settings.savedLimit": "How many pages to keep",
      "settings.savedHelp": "When there are more, the oldest saved page is deleted. Saved pages stay on this device only.",
      "reader.savedCount": "My saved pages ({count} of {limit})",
      "reader.groups": "Fields of study",
      "period.sages": "Sages",
      "period.geonim": "Geonim (to 1000)",
      "period.rishonim": "Rishonim (1000–1500)",
      "period.achronim": "Achronim (1500–1800)",
      "period.modern": "19th and 20th centuries (1800–1950)",
      "period.contemporary": "Contemporary (from 1950)",
      "tour.open": "Tour of the app",
      "tour.title": "What’s inside",
      "tour.close": "Close",
      "tour.prev": "Previous",
      "tour.next": "Next",
      "tour.step": "{n} of {total}",
      "tour.slide1": "Search books of halakha, mussar, thought and Hasidut: words near each other, with context and the book’s source.",
      "tour.slide2": "Study by field, book and chapter, with commentaries, saving, notes, downloading and marking as learned.",
      "tour.slide3": "Daily study: a monthly calendar for each cycle, such as the daily Rambam, the Chafetz Chaim and Shemirat HaLashon.",
      "tour.slide4": "The list of books: the popular ones first, by period or by author, and a box to find a book by its name or its author.",
      "reader.viewTopic": "By period",
      "reader.viewAuthor": "By author",
      "reader.bookView": "View",
      "reader.authorUnknown": "Author unknown",
      "period.core": "Popular books",
      "reader.bookFilter": "Find a book",
      "reader.noBook": "No book found",
      "period.other": "No period",
      "reader.group.halakha": "Halakhah",
      "reader.group.mussar": "Mussar",
      "reader.group.machshava": "Jewish Thought",
      "reader.group.chasidut": "Hasidut",
      "reader.searchLabel": "Search this book",
      "reader.searchPlaceholder": "Search this book",
      "reader.searchButton": "Search",
      "reader.searchNone": "Not found in this book",
      "reader.scope": "Search scope",
      "reader.scopeBook": "This book",
      "reader.scopeAll": "All books",
      "reader.searchPending": { one: "1 more book is loading — try again in a minute", other: "{n} more books are loading — try again in a minute" },
      "reader.searchAgain": "Search again",
      "reader.searchMore": "Show more",
      "reader.searchError": "The search failed",
      "reader.next": "Next",
      "reader.credit": "Text: {source} · {license} license",
      "reader.commentaries": "Commentaries",
      "reader.unaligned": "Comments that do not match the sections on this page:",
      "reader.commentaryError": "Couldn't load a commentary",
      "reader.commentaryCredit": "{name}: {source} · {license} license",
      "view.daily": "Daily study",
      "daily.cycle": "Cycle",
      "daily.today": "Today",
      "daily.calKind": "Calendar",
      "daily.calGregorian": "Gregorian",
      "daily.calHebrew": "Hebrew",
      "daily.calPrevious": "Previous month",
      "daily.calNext": "Next month",
      "daily.markLearned": "I learned this",
      "daily.learnedYes": "Learned ✓",
      "daily.kavanuDone": "Done · back to Az Kavanu",
      "daily.noReading": "No reading",
      "daily.open": "Open in the reader",
      "daily.sefaria": "On Sefaria",
      "daily.unavailable": "This page is not in our edition",
      "daily.none": "This cycle has no reading on this date",
      "daily.range": "Readings in this cycle: {first} to {last}",

      "howItWorks.title": "How does this work?",
      "howItWorks.p1": "A single word — also found with an attached clitic (ד/ל/ו/כ/ב, etc.) at the front, so searching \"שבת\" also finds \"בשבת\" and \"לשבת\".",
      "howItWorks.p2": "Several words in a row (no comma) — matches that consecutive phrase, including when the first word carries an attached clitic.",
      "howItWorks.p3": "A comma separates several independent terms to search (up to 5 at once).",

      "examples.ariaLabel": "Examples",

      "install.button": "Install",
      "install.helpHeading": "How to install",
      "install.iosStep1": "Tap the Share button ⬆️ in the toolbar",
      "install.iosStep2": "Scroll down and choose \"Add to Home Screen\"",
      "install.genericStep1": "Open your browser's menu (⋮ or ≡)",
      "install.genericStep2": "Choose \"Install app\" or \"Add to Home Screen\"",

      "waking.message": "Waking up the server… the first request after a while can take up to a minute.",

      "result.empty.title": 'No results found for "{query}"',
      "result.empty.body": "Try a different word, or check the spelling.",
      "result.showingOf": "Showing {shown} of {totalPhrase}",
      "result.total": { one: "1 result", other: "{n} results" },
      "result.showFullParagraph": "Show full paragraph",
      "matchKind.exact": "Exact match",
      "matchKind.withPrefix": "With attached prefix",
      "matchKind.exactTag": "{n} exact",
      "matchKind.withPrefixTag": "{n} with prefix",
      "openInSefaria": "Sefaria ↗",

      "copy.button": "Copy",
      "copy.done": "✓ Copied",
      "copy.toastCopied": "Quote copied",
      "copy.toastFailed": "Copy failed",
      "share.button": "Share",

      "more.button": "Show {n} more",
      "more.loading": "Loading…",
      "more.error": "Failed to load — try again",

      "connections.button": "Find connections between results with AI",
      "connections.answerLabel": "AI's answer:",
      "connections.loading": "Looking for connections…",
      "connections.settingsLink": "⚙ AI settings",
      "connections.orExternal": "or ask an external AI ↗",
      "connections.error.generic": "Couldn't find a connection right now",
      "connections.error.code.no_credential": "No AI key is available",
      "connections.error.code.own_key_failed": "Your own AI key didn't work — check it in AI settings.",
      "connections.error.tryOwnKey": "Open AI settings to add your own key, or ask an external AI instead:",
      "connections.noProvider.askFavorite": "Ask {favorite} ↗",
      "connections.noProvider.otherProvider": "A different AI?",
      "connections.selectHint": "Check at least 2 results to find a connection between them",
      "connections.selectHintOneMore": "Check at least 1 more result",
      "connections.selectedCount": { one: "1 result selected", other: "{n} results selected" },
      "connections.selectForAi": "Send to AI",
      "connections.selectionCapToast": "You can select up to {n} results at a time",

      "chat.continueButton": "Continue chatting with AI",
      "chat.heading": "Chat with AI",
      "chat.placeholder": "Ask a follow-up question…",
      "chat.send": "Send",
      "chat.thinking": "Thinking…",
      "chat.error.generic": "Couldn't send the message right now",

      "aiSettings.openButton": "⚙ AI settings",
      "aiSettings.heading": "AI settings",
      "aiSettings.close": "Close",
      "aiSettings.description": "\"Find connections between results\" uses a language model (AI) with your own key — free with a few providers. Without a key, you can ask an external AI (ChatGPT, Claude and more) in one click.",
      "aiSettings.trustNote": "A key you add is saved only in your own browser (localStorage), and your browser sends it straight to the provider you picked — it never goes to this app's server at all.",
      "aiSettings.localModels": "A local model (Ollama) works here too — your browser calls it directly. Start Ollama with OLLAMA_ORIGINS allowing this site.",

      "external.copiedToast": "Question copied — paste it into the chat that opens",
      "external.questionIntro": "Here are search results from halakhic, mussar and Jewish-thought texts. What connects them?",
      "external.googleAiMode": "Google AI Mode",

      "error.title": "Error",
      "error.generic": "Search failed",
      "error.code.empty": "Enter a word, name, or phrase to search",
      "error.code.too_many": "You can search for up to 5 terms at once",
      "error.code.invalid_query": "Enter text using Hebrew letters",
      "error.code.unknown_book": "That book isn't available",
      "footer.attributionHtml":
        "Texts from <a href=\"https://github.com/Sefaria/Sefaria-Export\" rel=\"noopener noreferrer\" target=\"_blank\">Sefaria</a>; each book's license is shown with it.",
      "footer.otherLicenses": "some parts under: {licenses}",
      "footer.credit": "Built by joka-7",
      "footer.attribution.from": "from",
      "footer.link.github": "GitHub",
      "footer.link.site": "Site",
      "footer.link.repo": "Code",
      "footer.link.privacy": "Privacy",
      "footer.link.email": "Email",
      "footer.link.feedback": "Feedback",
    },

    fr: {
      "meta.description": "Recherchez dans la halakha, le moussar et la pensée juive : mots, noms et expressions avec contexte ajustable.",
      "doc.title": "Helech va-Ruach — Recherche en halakha, moussar et pensée juive",

      "header.title": "Helech va-Ruach",
      "header.subtitle": "Recherche en halakha, moussar et pensée juive\nmots, noms et expressions — avec contexte",

      "settings.button": "Paramètres",
      "settings.heading": "Paramètres",
      "settings.close": "Fermer",
      "settings.languageHeading": "Langue",
      "settings.appsHeading": "Mes applications",
      "apps.shasRadar.name": "Shas Radar",
      "apps.shasRadar.desc": "Recherche et étude dans le Talmud",
      "apps.otVaOt.name": "Ot va-Ot",
      "apps.otVaOt.desc": "Recherche et étude dans le Tanakh",
      "apps.helechVaRuach.name": "Helech va-Ruach",
      "apps.helechVaRuach.desc": "Recherche et étude dans la halakha, le moussar, la hassidout et la pensée juive",
      "apps.kachMispar.name": "KachMispar",
      "apps.kachMispar.desc": "Des chiffres sur Israël, par localité : élections, recensement 2022, population, prénoms et économie",
      "apps.azKavanu.name": "Az Kavanu",
      "apps.azKavanu.desc": "Suivi et planification de l'étude",
      "apps.hub.name": "Toutes les applications",
      "apps.hub.desc": "Ce que fait chaque application, avec un lien vers chacune",
      "settings.linksHeading": "Liens",

      "search.label": "Mot, nom, expression, ou plusieurs séparés par une virgule",
      "search.placeholder": "par ex. {example}",
      "search.button": "Rechercher",
      "search.clearAriaLabel": "Effacer la recherche",

      "stepper.before": "Mots avant",
      "stepper.after": "Mots après",
      "stepper.less": "Moins",
      "stepper.more": "Plus",

      "unit.label": "Partie (optionnel)",
      "unit.all": "Tout le livre",
      "book.label": "Livre",
      "view.ariaLabel": "Affichage",
      "view.search": "Recherche",
      "view.read": "Étude",
      "reader.book": "Livre",
      "reader.unit": "Partie",
      "reader.page": "Chapitre",
      "reader.previous": "Précédent",
      "daily.stats": "{days} dans ce cycle · série en cours {streak} · la plus longue {best}",
      "daily.learnedDays": { one: "1 jour étudié", other: "{n} jours étudiés" },
      "reader.save": "Enregistrer",
      "reader.saved": "Enregistré ✓",
      "reader.noteLabel": "Note",
      "reader.noteHint": "Écrivez une note sur cette page. Elle reste dans ce navigateur seulement.",
      "reader.noteAdd": "+ Ajouter une note",
      "reader.noteRemove": "Supprimer cette note",
      "reader.noteMore": "et {n} de plus",
      "reader.notesDeleteAll": "Supprimer les {n} notes de cette page ?",
      "reader.notesHeading": "Notes",
      "reader.download": "Télécharger",
      "reader.downloadFailed": "Échec du téléchargement",
      "reader.savedList": "Enregistrés",
      "reader.delete": "Supprimer",
      "reader.done": "Marquer comme étudié",
      "reader.doneMarked": "Étudié ✓",
      "reader.saveFailed": "Échec de l'enregistrement",
      "reader.noSaved": "Rien d'enregistré",
      "settings.savedHeading": "Pages enregistrées",
      "settings.savedLimit": "Combien de pages garder",
      "settings.savedHelp": "Au-delà, la plus ancienne page enregistrée est supprimée. Elles restent sur cet appareil seulement.",
      "reader.savedCount": "Mes pages enregistrées ({count} sur {limit})",
      "reader.groups": "Domaines d'étude",
      "period.sages": "Sages",
      "period.geonim": "Gueonim (jusqu'en 1000)",
      "period.rishonim": "Richonim (1000–1500)",
      "period.achronim": "Aharonim (1500–1800)",
      "period.modern": "XIXe et XXe siècles (1800–1950)",
      "period.contemporary": "Contemporains (depuis 1950)",
      "tour.open": "Visite de l’application",
      "tour.title": "Ce que contient l’application",
      "tour.close": "Fermer",
      "tour.prev": "Précédent",
      "tour.next": "Suivant",
      "tour.step": "{n} sur {total}",
      "tour.slide1": "Cherchez dans des livres de halakha, de moussar, de pensée et de hassidout : des mots proches, avec le contexte et la source du livre.",
      "tour.slide2": "Étudiez par domaine, livre et chapitre, avec commentaires, enregistrement, notes, téléchargement et marquage comme étudié.",
      "tour.slide3": "Étude quotidienne : un calendrier mensuel pour chaque cycle, comme le Rambam quotidien, le Hafets Haïm et Shemirat HaLashon.",
      "tour.slide4": "La liste des livres : les plus courants d’abord, par époque ou par auteur, et une zone pour trouver un livre par son nom ou son auteur.",
      "reader.viewTopic": "Par époque",
      "reader.viewAuthor": "Par auteur",
      "reader.bookView": "Affichage",
      "reader.authorUnknown": "Auteur inconnu",
      "period.core": "Livres courants",
      "reader.bookFilter": "Chercher un livre",
      "reader.noBook": "Aucun livre trouvé",
      "period.other": "Sans période",
      "reader.group.halakha": "Halakha",
      "reader.group.mussar": "Moussar",
      "reader.group.machshava": "Pensée juive",
      "reader.group.chasidut": "Hassidout",
      "reader.searchLabel": "Chercher dans ce livre",
      "reader.searchPlaceholder": "Chercher dans ce livre",
      "reader.searchButton": "Chercher",
      "reader.searchNone": "Introuvable dans ce livre",
      "reader.scope": "Portée de la recherche",
      "reader.scopeBook": "Ce livre",
      "reader.scopeAll": "Tous les livres",
      "reader.searchPending": { one: "1 livre de plus se charge — réessayez dans une minute", other: "{n} livres de plus se chargent — réessayez dans une minute" },
      "reader.searchAgain": "Chercher encore",
      "reader.searchMore": "Voir plus",
      "reader.searchError": "La recherche a échoué",
      "reader.next": "Suivant",
      "reader.credit": "Texte : {source} · licence {license}",
      "reader.commentaries": "Commentaires",
      "reader.unaligned": "Commentaires qui ne correspondent pas aux sections de cette page :",
      "reader.commentaryError": "Impossible de charger un commentaire",
      "reader.commentaryCredit": "{name} : {source} · licence {license}",
      "view.daily": "Étude quotidienne",
      "daily.cycle": "Cycle",
      "daily.today": "Aujourd'hui",
      "daily.calKind": "Calendrier",
      "daily.calGregorian": "Grégorien",
      "daily.calHebrew": "Hébraïque",
      "daily.calPrevious": "Mois précédent",
      "daily.calNext": "Mois suivant",
      "daily.markLearned": "J'ai étudié",
      "daily.learnedYes": "Étudié ✓",
      "daily.kavanuDone": "Terminé · retour à Az Kavanu",
      "daily.noReading": "Pas de lecture",
      "daily.open": "Ouvrir dans le lecteur",
      "daily.sefaria": "Sur Sefaria",
      "daily.unavailable": "Cette page n'est pas dans notre édition",
      "daily.none": "Ce cycle n'a pas de lecture à cette date",
      "daily.range": "Lectures de ce cycle : du {first} au {last}",

      "howItWorks.title": "Comment ça marche ?",
      "howItWorks.p1": "Un seul mot — trouvé aussi avec une lettre de liaison attachée au début (ד/ל/ו/כ/ב, etc.), par exemple une recherche de « שבת » trouve aussi « בשבת » et « לשבת ».",
      "howItWorks.p2": "Plusieurs mots à la suite (sans virgule) — trouve cette expression consécutive, y compris quand le premier mot porte une lettre de liaison attachée.",
      "howItWorks.p3": "Une virgule sépare plusieurs termes indépendants à rechercher (jusqu'à 5 à la fois).",

      "examples.ariaLabel": "Exemples",

      "install.button": "Installer",
      "install.helpHeading": "Comment installer",
      "install.iosStep1": "Appuyez sur le bouton Partager ⬆️ dans la barre d'outils",
      "install.iosStep2": "Faites défiler et choisissez « Sur l'écran d'accueil »",
      "install.genericStep1": "Ouvrez le menu du navigateur (⋮ ou ≡)",
      "install.genericStep2": "Choisissez « Installer l'application » ou « Ajouter à l'écran d'accueil »",

      "waking.message": "Réveil du serveur… la première requête après une pause peut prendre jusqu'à une minute.",

      "result.empty.title": 'Aucun résultat trouvé pour « {query} »',
      "result.empty.body": "Essayez un autre mot, ou vérifiez l'orthographe.",
      "result.showingOf": "Affichage de {shown} sur {totalPhrase}",
      "result.total": { one: "1 résultat", other: "{n} résultats" },
      "result.showFullParagraph": "Afficher le passage complet",
      "matchKind.exact": "Correspondance exacte",
      "matchKind.withPrefix": "Avec lettre de liaison",
      "matchKind.exactTag": "{n} exact",
      "matchKind.withPrefixTag": "{n} avec préfixe",
      "openInSefaria": "Sefaria ↗",

      "copy.button": "Copier",
      "copy.done": "✓ Copié",
      "copy.toastCopied": "Citation copiée",
      "copy.toastFailed": "Échec de la copie",
      "share.button": "Partager",

      "more.button": "Afficher {n} de plus",
      "more.loading": "Chargement…",
      "more.error": "Échec du chargement — réessayez",

      "connections.button": "Trouver des liens entre les résultats avec l'IA",
      "connections.answerLabel": "Réponse de l'IA :",
      "connections.loading": "Recherche de liens…",
      "connections.settingsLink": "⚙ Paramètres IA",
      "connections.orExternal": "ou demandez à une IA externe ↗",
      "connections.error.generic": "Impossible de trouver un lien pour le moment",
      "connections.error.code.no_credential": "Aucune clé IA n'est disponible",
      "connections.error.code.own_key_failed": "Votre propre clé IA n'a pas fonctionné — vérifiez-la dans les réglages IA.",
      "connections.error.tryOwnKey": "Ouvrez les paramètres IA pour ajouter votre propre clé, ou demandez à une IA externe :",
      "connections.noProvider.askFavorite": "Demandez à {favorite} ↗",
      "connections.noProvider.otherProvider": "Une autre IA ?",
      "connections.selectHint": "Cochez au moins 2 résultats pour trouver un lien entre eux",
      "connections.selectHintOneMore": "Cochez au moins 1 résultat de plus",
      "connections.selectedCount": { one: "1 résultat sélectionné", other: "{n} résultats sélectionnés" },
      "connections.selectForAi": "Envoyer à l'IA",
      "connections.selectionCapToast": "Vous pouvez sélectionner jusqu'à {n} résultats à la fois",

      "chat.continueButton": "Continuer la conversation avec l'IA",
      "chat.heading": "Conversation avec l'IA",
      "chat.placeholder": "Posez une question complémentaire…",
      "chat.send": "Envoyer",
      "chat.thinking": "Réflexion…",
      "chat.error.generic": "Impossible d'envoyer le message pour le moment",

      "aiSettings.openButton": "⚙ Paramètres IA",
      "aiSettings.heading": "Paramètres IA",
      "aiSettings.close": "Fermer",
      "aiSettings.description": "« Trouver des liens entre les résultats » utilise un modèle de langage (IA) avec votre propre clé — gratuite chez plusieurs fournisseurs. Sans clé, vous pouvez interroger une IA externe (ChatGPT, Claude, etc.) en un clic.",
      "aiSettings.trustNote": "Une clé que vous ajoutez n'est enregistrée que dans votre propre navigateur (localStorage), et votre navigateur l'envoie directement au fournisseur choisi — elle n'est jamais envoyée au serveur de cette application.",
      "aiSettings.localModels": "Un modèle local (Ollama) fonctionne aussi ici — votre navigateur l'appelle directement. Lancez Ollama avec OLLAMA_ORIGINS autorisant ce site.",

      "external.copiedToast": "Question copiée — collez-la dans le chat qui s'ouvre",
      "external.questionIntro": "Voici des résultats de recherche dans des textes de halakha, de moussar et de pensée juive. Qu'est-ce qui les relie ?",
      "external.googleAiMode": "Mode IA de Google",

      "error.title": "Erreur",
      "error.generic": "La recherche a échoué",
      "error.code.empty": "Saisissez un mot, un nom ou une expression à rechercher",
      "error.code.too_many": "Vous pouvez rechercher jusqu'à 5 termes à la fois",
      "error.code.invalid_query": "Saisissez un texte en lettres hébraïques",
      "error.code.unknown_book": "Ce livre n'est pas disponible",
      "footer.attributionHtml":
        "Textes provenant de <a href=\"https://github.com/Sefaria/Sefaria-Export\" rel=\"noopener noreferrer\" target=\"_blank\">Sefaria</a> ; la licence de chaque livre est indiquée avec lui.",
      "footer.otherLicenses": "certaines parties sous licence : {licenses}",
      "footer.credit": "Créé par joka-7",
      "footer.attribution.from": "provenant de",
      "footer.link.github": "GitHub",
      "footer.link.site": "Site",
      "footer.link.repo": "Code",
      "footer.link.privacy": "Confidentialité",
      "footer.link.email": "E-mail",
      "footer.link.feedback": "Avis",
    },
  };

  // A fixed, always-Hebrew example shown inside the search placeholder and
  // the example chips in every locale -- the field itself only ever accepts
  // Hebrew/Aramaic text.
  var PLACEHOLDER_EXAMPLE = "שבת, מלאכה";

  var LOCALES = ["he", "en", "fr"];
  var DEFAULT_LOCALE = "he";

  // Locale used for Intl.NumberFormat-style grouping (footer counts, result
  // totals). Hebrew UI keeps Hebrew-Indic grouping via he-IL.
  var NUMBER_LOCALE = { he: "he-IL", en: "en-US", fr: "fr-FR" };

  function isSupported(locale) {
    return LOCALES.indexOf(locale) !== -1;
  }

  /* Fill {token} placeholders in a template string from a vars object. */
  function interpolate(template, vars) {
    if (!vars) return template;
    return template.replace(/\{(\w+)\}/g, function (match, key) {
      return Object.prototype.hasOwnProperty.call(vars, key) ? vars[key] : match;
    });
  }

  /*
   * t(locale, key, vars) — plain string lookup with interpolation.
   * Falls back to Hebrew, then to the key itself, so a missing translation
   * never renders as literal "undefined" in the UI.
   */
  function t(locale, key, vars) {
    var table = STRINGS[locale] || STRINGS[DEFAULT_LOCALE];
    var template = table[key];
    if (template == null) template = STRINGS[DEFAULT_LOCALE][key];
    if (template == null) return key;
    if (typeof template !== "string") return key; // a plural table, not a plain string
    return interpolate(template, vars);
  }

  /*
   * plural(locale, key, n) — picks "one"/"two"/"other" from a plural table
   * and interpolates {n} with locale-appropriate digit grouping. Hebrew has
   * a dedicated dual form (two results are "שתי תוצאות" rather than
   * "2 תוצאות"); English and French only distinguish one/other.
   */
  function plural(locale, key, n) {
    var table = (STRINGS[locale] || STRINGS[DEFAULT_LOCALE])[key];
    if (!table) return String(n);
    var form = n === 1 ? "one" : (n === 2 && table.two) ? "two" : "other";
    var template = table[form] || table.other;
    return interpolate(template, { n: formatNumber(locale, n) });
  }

  function formatNumber(locale, n) {
    try {
      return n.toLocaleString(NUMBER_LOCALE[locale] || NUMBER_LOCALE[DEFAULT_LOCALE]);
    } catch (err) {
      return String(n);
    }
  }

  return {
    LOCALES: LOCALES,
    DEFAULT_LOCALE: DEFAULT_LOCALE,
    PLACEHOLDER_EXAMPLE: PLACEHOLDER_EXAMPLE,
    isSupported: isSupported,
    t: t,
    plural: plural,
    formatNumber: formatNumber,
  };
})();
