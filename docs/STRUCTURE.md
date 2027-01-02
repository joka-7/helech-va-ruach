# Repository structure

Every file in this repo and what is inside it. The tree below is **generated** —
run `python scripts/gen_tree.py --project . --output docs/STRUCTURE.md` to
refresh it, and never edit between the markers by hand.

<!-- BEGIN GENERATED TREE (depth=all entries=all) -->
```text
helech-va-ruach/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug.yml
│   │   └── feature.yml
│   ├── workflows/
│   │   ├── android.yml
│   │   ├── ci.yml
│   │   ├── security.yml
│   │   └── shared-files.yml
│   ├── copilot-instructions.md
│   └── dependabot.yml
├── app/
│   ├── access_log.py         # Keeps what identifies a visitor out of the server's access log.
│   ├── ai.py                 # AI-assisted analysis: the prompt for finding connections across search results.
│   ├── body_limit.py         # A cap on the size of a request's body, checked before anything parses it.
│   ├── books.py              # The books the app can search, which are enabled, and which are loaded.
│   ├── citation.py           # Where a passage sits in its book, and how that location is cited.
│   ├── client_errors.py      # Errors that visitors' browsers report, written to the server log.
│   ├── corpus.py             # Loading and indexing the Talmud corpus.
│   ├── daily.py              # Daily study: what the worldwide cycles reach on a date, mapped onto this app's books.
│   ├── english_search.py     # Search in the English translations of the books, through an index kept in a file on disk.
│   ├── feedback.py           # User feedback: validate a report and file it as an issue in the app's GitHub repository.
│   ├── health.py             # The memory report behind ``/api/health/memory``: what is resident and how the cache has fared.
│   ├── hebrew.py             # Hebrew/Aramaic text normalization primitives.
│   ├── lru.py                # A small thread-safe LRU cache with a size bound, pinned keys and counters.
│   ├── main.py               # FastAPI application.
│   ├── memory_guard.py       # Keep the process under a memory budget by dropping cached data before loading more.
│   ├── operator_token.py     # The secret that unlocks the operator-only health figures.
│   ├── process_memory.py     # How much memory the server process is using, read from Linux's /proc.
│   ├── rate_limit.py         # Per-client request limits for the API: a token bucket per client address.
│   ├── read_search.py        # Searching inside one readable book, by scanning its pages.
│   ├── read_store.py         # The reading archives: every book, one zip each, read a page at a time.
│   ├── reader.py             # Shaping one page of a book for reading: its text, its citation and where to go next.
│   ├── search.py             # Talmud search: exact word, attached-prefix, exact phrase, and KWIC context.
│   └── translation_store.py  # The English translations of the reading archives, read a page at a time.
├── data/
│   ├── read/
│   │   ├── abudarham.zip
│   │   ├── agra-dekala.zip
│   │   ├── ahavat-chesed.zip
│   │   ├── ahavat-david.zip
│   │   ├── ahavat-yisrael.zip
│   │   ├── akeidat-yitzchak.zip
│   │   ├── arukh-hashulchan.zip
│   │   ├── arvei-nachal.zip
│   │   ├── ateret-zekenim.zip
│   │   ├── avodat-hakodesh.zip
│   │   ├── avodat-yisrael.zip
│   │   ├── baal-shem-tov.zip
│   │   ├── bach.zip
│   │   ├── baer-hetev.zip
│   │   ├── bat-ayin.zip
│   │   ├── be-er-hagolah.zip
│   │   ├── bechinat-olam.zip
│   │   ├── bedek-habayit-on-torat-habayit-haarokh.zip
│   │   ├── bedikat-hasakin.zip
│   │   ├── beer-hagolah.zip
│   │   ├── beer-mayim-chaim-on-chafetz-chaim.zip
│   │   ├── beit-aharon.zip
│   │   ├── beit-elohim.zip
│   │   ├── beit-meir.zip
│   │   ├── beit-shmuel.zip
│   │   ├── beit-yisrael-ruzhin.zip
│   │   ├── beit-yosef.zip
│   │   ├── ben-porat-yosef.zip
│   │   ├── bepardes-hachasidut-vehakabbalah.zip
│   │   ├── beur-hagra.zip
│   │   ├── binat-adam.zip
│   │   ├── biur-halacha.zip
│   │   ├── bnei-machshava-tova.zip
│   │   ├── bnei-yissaschar.zip
│   │   ├── brit-moshe.zip
│   │   ├── brit-olam-on-sefer-chasidim.zip
│   │   ├── chafetz-chaim.zip
│   │   ├── chanah-ariel.zip
│   │   ├── chatam-sofer-sa.zip
│   │   ├── chayei-adam.zip
│   │   ├── chayei-moharan.zip
│   │   ├── chayyim-vachesed.zip
│   │   ├── chelkat-mechokek.zip
│   │   ├── cheshbon-hanefesh.zip
│   │   ├── chiddushei-harim-on-torah.zip
│   │   ├── chok-yaakov.zip
│   │   ├── chokhmat-adam.zip
│   │   ├── chokhmat-shlomo-sa.zip
│   │   ├── commentary-on-sefer-hamitzvot-of-rasag.zip
│   │   ├── dagul-merevava.zip
│   │   ├── darkhei-moshe.zip
│   │   ├── darkhei-yesharim.zip
│   │   ├── davar-beitto.zip
│   │   ├── degel-machaneh-ephraim.zip
│   │   ├── derashat-shabbat-hagadol.zip
│   │   ├── derashot-haran.zip
│   │   ├── derekh-hashem.zip
│   │   ├── derekh-mitzvotekha.zip
│   │   ├── derush-al-hatorah.zip
│   │   ├── divrei-chalomot.zip
│   │   ├── divrei-emet.zip
│   │   ├── divrei-soferim.zip
│   │   ├── dover-tzedek.zip
│   │   ├── drashot-maharal.zip
│   │   ├── drisha.zip
│   │   ├── duties-of-the-heart.zip
│   │   ├── eight-chapters.zip
│   │   ├── eliyah-rabbah.zip
│   │   ├── eshel-avraham.zip
│   │   ├── essay-on-fundamentals.zip
│   │   ├── et-haochel.zip
│   │   ├── ezer-mikodesh.zip
│   │   ├── geder-olam.zip
│   │   ├── gevurat-anashim.zip
│   │   ├── gevurot-hashem.zip
│   │   ├── guide-for-the-perplexed.zip
│   │   ├── haagur.zip
│   │   ├── haamek-sheilah-on-sheiltot-drav-achai-gaon.zip
│   │   ├── haemunot-vehadeot.zip
│   │   ├── haggahot-chadashot-on-sefer-mitzvot-katan.zip
│   │   ├── haggahot-imrei-barukh.zip
│   │   ├── haggahot-of-radal-on-sefer-haparnas.zip
│   │   ├── haggahot-rabbeinu-peretz-on-sefer-mitzvot-katan.zip
│   │   ├── hahalakhah-kochah-vetafkidah.zip
│   │   ├── hakhsharat-haavrekhim.zip
│   │   ├── hasagot-haraavad.zip
│   │   ├── hasagot-haramban-on-sefer-hamitzvot.zip
│   │   ├── horeb.zip
│   │   ├── iggeret-hagra.zip
│   │   ├── iggeret-haramban.zip
│   │   ├── imrei-binah.zip
│   │   ├── imrei-shefer.zip
│   │   ├── irin-kadishin-tinyana.zip
│   │   ├── irin-kadishin-tlitaa.zip
│   │   ├── irin-kadishin.zip
│   │   ├── issur-veheter-haarokh.zip
│   │   ├── issur-veheter-lerashi.zip
│   │   ├── issur-vheter-lrabbeinu-yerucham.zip
│   │   ├── kad-hakemach.zip
│   │   ├── kaf-achat.zip
│   │   ├── kaf-hachayim.zip
│   │   ├── kav-hayashar.zip
│   │   ├── kedushat-levi.zip
│   │   ├── kereti.zip
│   │   ├── keset-hasofer.zip
│   │   ├── kesher-gudal.zip
│   │   ├── kessef-hakodashim.zip
│   │   ├── kessef-mishneh.zip
│   │   ├── keter-shem-tov.zip
│   │   ├── ketzot-hachoshen.zip
│   │   ├── kinaat-sofrim-on-sefer-hamitzvot.zip
│   │   ├── kiryat-sefer.zip
│   │   ├── kitzur-sefer-haredim-of-rabbi-elazar-azcari.zip
│   │   ├── kitzur-shulchan-arukh.zip
│   │   ├── kol-bo.zip
│   │   ├── kol-hator.zip
│   │   ├── kometz-haminchah.zip
│   │   ├── kuntres-chovat-hashemirah.zip
│   │   ├── kuntres-sefat-tamim.zip
│   │   ├── kuzari.zip
│   │   ├── lechem-mishneh.zip
│   │   ├── leket-yosher.zip
│   │   ├── lenevukhei-hador.zip
│   │   ├── letter-from-ramban-to-his-son.zip
│   │   ├── letter-to-the-ten-lost-tribes-of-israel.zip
│   │   ├── lev-sameach.zip
│   │   ├── levushei-serad.zip
│   │   ├── likkutei-etzot.zip
│   │   ├── likkutei-hapardes.zip
│   │   ├── likkutei-maamarim.zip
│   │   ├── likkutei-torah.zip
│   │   ├── likutei-moharan.zip
│   │   ├── ma-alot-hamiddot.zip
│   │   ├── ma-amar-torat-habayit.zip
│   │   ├── ma-amar-tzipita-leyeshuah.zip
│   │   ├── maamar-hador.zip
│   │   ├── maaseh-rav.zip
│   │   ├── machshavot-charutz.zip
│   │   ├── machzor-vitry.zip
│   │   ├── magen-avraham.zip
│   │   ├── maggid-devarav-leyaakov.zip
│   │   ├── maggid-mishneh.zip
│   │   ├── maor-vashemesh.zip
│   │   ├── marganita-tava-on-sefer-hamitzvot.zip
│   │   ├── mateh-efrayim.zip
│   │   ├── mateh-yehonatan.zip
│   │   ├── matteh-dan.zip
│   │   ├── megillat-esther-on-sefer-hamitzvot.zip
│   │   ├── mei-hashiloach.zip
│   │   ├── meirat-einayim.zip
│   │   ├── mekor-mayim-chayim-on-baal-shem-tov.zip
│   │   ├── menorat-hamaor.zip
│   │   ├── meor-einayim.zip
│   │   ├── meshiv-hataanah.zip
│   │   ├── meshiv-tzedek.zip
│   │   ├── mesillat-yesharim.zip
│   │   ├── mevo-hashearim.zip
│   │   ├── midbar-shur.zip
│   │   ├── middot-haraayah.zip
│   │   ├── midrash-haittamari.zip
│   │   ├── midrash-pinchas.zip
│   │   ├── migdal-oz.zip
│   │   ├── minchat-chinukh.zip
│   │   ├── minchat-kenaot.zip
│   │   ├── mishmeret-habayit-on-torat-habayit-haaroch.zip
│   │   ├── mishnah-berurah.zip
│   │   ├── mishneh-lamelech.zip
│   │   ├── mishneh-torah.zip
│   │   ├── mivchar-hapeninim.zip
│   │   ├── moreh-beetzba.zip
│   │   ├── musar-avikha.zip
│   │   ├── nefesh-hachayim.zip
│   │   ├── nehar-misrayim.zip
│   │   ├── ner-mitzvah.zip
│   │   ├── netiv-chayim.zip
│   │   ├── netiv-chesed-on-ahavat-chesed.zip
│   │   ├── netivot-beurim.zip
│   │   ├── netivot-hidushim.zip
│   │   ├── netivot-olam.zip
│   │   ├── netzach-yisrael.zip
│   │   ├── nineteen-letters.zip
│   │   ├── nishmat-adam.zip
│   │   ├── noam-elimelekh.zip
│   │   ├── od-yosef-chai-halakhot.zip
│   │   ├── ohev-yisrael.zip
│   │   ├── ohr-hameir.zip
│   │   ├── ohr-hashem.zip
│   │   ├── ohr-lashamayim.zip
│   │   ├── ohr-sameach.zip
│   │   ├── ohr-zarua-latzadik.zip
│   │   ├── ohr-zarua.zip
│   │   ├── olat-reiyah.zip
│   │   ├── orchot-chaim-l-harosh.zip
│   │   ├── orchot-tzadikim.zip
│   │   ├── orot-hakodesh.zip
│   │   ├── orot-hateshuvah.zip
│   │   ├── orot-hatorah.zip
│   │   ├── orot.zip
│   │   ├── parashat-derakhim.zip
│   │   ├── pele-yoetz.zip
│   │   ├── peleti.zip
│   │   ├── peninei-halakhah.zip
│   │   ├── peri-haaretz.zip
│   │   ├── peri-tzadik.zip
│   │   ├── perush-kadmon-on-sefer-chasidim.zip
│   │   ├── pitchei-teshuva.zip
│   │   ├── poked-akarim.zip
│   │   ├── prisha.zip
│   │   ├── publishers-haggahot-on-sefer-haparnas.zip
│   │   ├── rabbi-akiva-eiger-sa.zip
│   │   ├── resisei-layla.zip
│   │   ├── sansan-leyair.zip
│   │   ├── seder-hayom.zip
│   │   ├── seder-troyes.zip
│   │   ├── sefat-emet.zip
│   │   ├── sefer-chasidim.zip
│   │   ├── sefer-hachaim.zip
│   │   ├── sefer-hachinukh.zip
│   │   ├── sefer-haikkarim.zip
│   │   ├── sefer-haitim.zip
│   │   ├── sefer-hamachkim.zip
│   │   ├── sefer-hamakhria.zip
│   │   ├── sefer-hamelitzah.zip
│   │   ├── sefer-hamiddot.zip
│   │   ├── sefer-hamitzvot-of-rasag.zip
│   │   ├── sefer-hamitzvot.zip
│   │   ├── sefer-haorah.zip
│   │   ├── sefer-haparnas.zip
│   │   ├── sefer-haterumah.zip
│   │   ├── sefer-hayashar.zip
│   │   ├── sefer-hayirah.zip
│   │   ├── sefer-mitzvot-gadol.zip
│   │   ├── sefer-mitzvot-katan.zip
│   │   ├── sefer-yereim.zip
│   │   ├── sha-ar-hagemul-of-the-ramban.zip
│   │   ├── sha-arei-teshuvah.zip
│   │   ├── shaar-hamayim-haaroch.zip
│   │   ├── shaar-hamayim-hakatzar.zip
│   │   ├── shaarei-avodah.zip
│   │   ├── shaarei-ephraim.zip
│   │   ├── shaarei-hayichud-veemunah.zip
│   │   ├── shaarei-teshuvah-sa.zip
│   │   ├── shabbat-haaretz.zip
│   │   ├── shakh.zip
│   │   ├── sheilat-shalom-on-sheiltot-drav-achai-gaon.zip
│   │   ├── sheiltot-drav-achai-gaon.zip
│   │   ├── shekel-hakodesh.zip
│   │   ├── shem-mishmuel.zip
│   │   ├── shemirat-halashon.zip
│   │   ├── shemonah-kevatzim.zip
│   │   ├── shenei-luchot-haberit.zip
│   │   ├── shev-shmateta.zip
│   │   ├── shevet-musar.zip
│   │   ├── shibbolei-haleket.zip
│   │   ├── shivchei-habesht.zip
│   │   ├── shivchei-haran.zip
│   │   ├── shomer-yisrael.zip
│   │   ├── shulchan-arukh.zip
│   │   ├── shulchan-shel-arba.zip
│   │   ├── sichat-malakhei-hasharet.zip
│   │   ├── sichat-shedim.zip
│   │   ├── sichot-haran.zip
│   │   ├── siddur-rashi.zip
│   │   ├── sidduro-shel-shabbat.zip
│   │   ├── simlah-chadashah.zip
│   │   ├── sippurei-maasiyot.zip
│   │   ├── sod-yesharim.zip
│   │   ├── taamei-haminhagim.zip
│   │   ├── takanat-hashavin.zip
│   │   ├── tanya.zip
│   │   ├── tashbetz-katan.zip
│   │   ├── the-sabbath-epistle.zip
│   │   ├── the-wars-of-the-lord.zip
│   │   ├── tiferet-shlomo.zip
│   │   ├── tiferet-yisrael-yd.zip
│   │   ├── tiferet-yisrael.zip
│   │   ├── toafot-reem.zip
│   │   ├── toldot-yaakov-yosef.zip
│   │   ├── tomer-devorah.zip
│   │   ├── torah-ohr.zip
│   │   ├── torat-habayit-haaroch.zip
│   │   ├── torat-habayit-hakatzar.zip
│   │   ├── torat-haolah.zip
│   │   ├── torat-hashlamim.zip
│   │   ├── tumim.zip
│   │   ├── tur.zip
│   │   ├── turei-zahav.zip
│   │   ├── tzav-vezeruz.zip
│   │   ├── tzavaat-harivash.zip
│   │   ├── tzidkat-hatzadik.zip
│   │   ├── tziporen-shamir.zip
│   │   ├── tzofnat-paneach.zip
│   │   ├── urim.zip
│   │   ├── ya-arot-devash-i.zip
│   │   ├── ya-arot-devash-ii.zip
│   │   ├── yad-avraham.zip
│   │   ├── yad-ephraim.zip
│   │   ├── yakar-mipaz.zip
│   │   ├── yesod-hateshuvah.zip
│   │   ├── yesod-hayirah.zip
│   │   ├── yesod-mora-vesod-hatorah.zip
│   │   ├── yesod-veshoresh-haavodah.zip
│   │   ├── yismach-moshe.zip
│   │   ├── yisrael-kedoshim.zip
│   │   ├── yosef-beseder.zip
│   │   ├── yosher-divrei-emet.zip
│   │   ├── zera-kodesh.zip
│   │   └── zohar-harakia.zip
│   ├── read-en/
│   │   ├── akeidat-yitzchak.zip
│   │   ├── bnei-machshava-tova.zip
│   │   ├── chafetz-chaim.zip
│   │   ├── derashot-haran.zip
│   │   ├── derekh-hashem.zip
│   │   ├── duties-of-the-heart.zip
│   │   ├── eight-chapters.zip
│   │   ├── essay-on-fundamentals.zip
│   │   ├── guide-for-the-perplexed.zip
│   │   ├── hakhsharat-haavrekhim.zip
│   │   ├── iggeret-hagra.zip
│   │   ├── iggeret-haramban.zip
│   │   ├── kav-hayashar.zip
│   │   ├── kedushat-levi.zip
│   │   ├── kitzur-shulchan-arukh.zip
│   │   ├── kol-hator.zip
│   │   ├── kuzari.zip
│   │   ├── lenevukhei-hador.zip
│   │   ├── letter-from-ramban-to-his-son.zip
│   │   ├── letter-to-the-ten-lost-tribes-of-israel.zip
│   │   ├── likkutei-etzot.zip
│   │   ├── likutei-moharan.zip
│   │   ├── ma-amar-tzipita-leyeshuah.zip
│   │   ├── maamar-hador.zip
│   │   ├── mesillat-yesharim.zip
│   │   ├── mevo-hashearim.zip
│   │   ├── mishneh-torah.zip
│   │   ├── mivchar-hapeninim.zip
│   │   ├── musar-avikha.zip
│   │   ├── nefesh-hachayim.zip
│   │   ├── nineteen-letters.zip
│   │   ├── orchot-chaim-l-harosh.zip
│   │   ├── orchot-tzadikim.zip
│   │   ├── orot-hateshuvah.zip
│   │   ├── sefer-hachinukh.zip
│   │   ├── sefer-haikkarim.zip
│   │   ├── sefer-hamiddot.zip
│   │   ├── sefer-hayashar.zip
│   │   ├── sefer-hayirah.zip
│   │   ├── sha-arei-teshuvah.zip
│   │   ├── shekel-hakodesh.zip
│   │   ├── shemirat-halashon.zip
│   │   ├── shivchei-haran.zip
│   │   ├── shulchan-shel-arba.zip
│   │   ├── sichot-haran.zip
│   │   ├── sippurei-maasiyot.zip
│   │   ├── the-sabbath-epistle.zip
│   │   ├── tomer-devorah.zip
│   │   ├── tzav-vezeruz.zip
│   │   ├── tzavaat-harivash.zip
│   │   ├── yesod-hayirah.zip
│   │   └── yesod-mora-vesod-hatorah.zip
│   ├── daily-hebcal.json.gz
│   ├── duties-of-the-heart.json.gz
│   ├── gevurot-hashem.json.gz
│   ├── guide-for-the-perplexed.json.gz
│   ├── horeb.json.gz
│   ├── kitzur-shulchan-arukh.json.gz
│   ├── kuzari.json.gz
│   ├── lenevukhei-hador.json.gz
│   ├── maamar-hador.json.gz
│   ├── mesillat-yesharim.json.gz
│   ├── midbar-shur.json.gz
│   ├── middot-haraayah.json.gz
│   ├── mishnah-berurah.json.gz
│   ├── mishneh-torah.json.gz
│   ├── musar-avikha.json.gz
│   ├── nefesh-hachayim.json.gz
│   ├── netivot-olam.json.gz
│   ├── olat-reiyah.json.gz
│   ├── orchot-tzadikim.json.gz
│   ├── orot-hakodesh.json.gz
│   ├── orot-hateshuvah.json.gz
│   ├── orot-hatorah.json.gz
│   ├── orot.json.gz
│   ├── peninei-halakhah.json.gz
│   ├── periods.json
│   ├── sefat-emet.json.gz
│   ├── sefer-hachinukh.json.gz
│   ├── sefer-haikkarim.json.gz
│   ├── shemirat-halashon.json.gz
│   ├── shemonah-kevatzim.json.gz
│   ├── shulchan-arukh.json.gz
│   ├── tanya.json.gz
│   └── tur.json.gz
├── docs/
│   ├── HLD.md
│   ├── LLD.md
│   └── STRUCTURE.md
├── frontend/
│   ├── src/
│   │   ├── FreeChat.tsx
│   │   ├── browserAi.ts
│   │   ├── failureCause.ts
│   │   ├── main.tsx
│   │   ├── modelDiscovery.ts
│   │   ├── modelName.ts
│   │   └── names.ts
│   ├── .gitignore
│   ├── .prettierrc
│   ├── README.md          # frontend/
│   ├── eslint.config.js
│   ├── package-lock.json
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts
├── mobile/
│   ├── android/
│   │   ├── app/
│   │   │   ├── src/
│   │   │   │   └── main/
│   │   │   │       ├── java/
│   │   │   │       │   └── io/
│   │   │   │       │       └── github/
│   │   │   │       │           └── joka7/
│   │   │   │       │               └── helechvaruach/
│   │   │   │       │                   └── MainActivity.java
│   │   │   │       ├── res/
│   │   │   │       │   ├── drawable/
│   │   │   │       │   │   └── splash.png
│   │   │   │       │   ├── drawable-land-hdpi/
│   │   │   │       │   │   └── splash.png
│   │   │   │       │   ├── drawable-land-mdpi/
│   │   │   │       │   │   └── splash.png
│   │   │   │       │   ├── drawable-land-xhdpi/
│   │   │   │       │   │   └── splash.png
│   │   │   │       │   ├── drawable-land-xxhdpi/
│   │   │   │       │   │   └── splash.png
│   │   │   │       │   ├── drawable-land-xxxhdpi/
│   │   │   │       │   │   └── splash.png
│   │   │   │       │   ├── drawable-port-hdpi/
│   │   │   │       │   │   └── splash.png
│   │   │   │       │   ├── drawable-port-mdpi/
│   │   │   │       │   │   └── splash.png
│   │   │   │       │   ├── drawable-port-xhdpi/
│   │   │   │       │   │   └── splash.png
│   │   │   │       │   ├── drawable-port-xxhdpi/
│   │   │   │       │   │   └── splash.png
│   │   │   │       │   ├── drawable-port-xxxhdpi/
│   │   │   │       │   │   └── splash.png
│   │   │   │       │   ├── layout/
│   │   │   │       │   │   └── activity_main.xml
│   │   │   │       │   ├── mipmap-anydpi-v26/
│   │   │   │       │   │   ├── ic_launcher.xml
│   │   │   │       │   │   └── ic_launcher_round.xml
│   │   │   │       │   ├── mipmap-hdpi/
│   │   │   │       │   │   ├── ic_launcher.png
│   │   │   │       │   │   ├── ic_launcher_foreground.png
│   │   │   │       │   │   └── ic_launcher_round.png
│   │   │   │       │   ├── mipmap-mdpi/
│   │   │   │       │   │   ├── ic_launcher.png
│   │   │   │       │   │   ├── ic_launcher_foreground.png
│   │   │   │       │   │   └── ic_launcher_round.png
│   │   │   │       │   ├── mipmap-xhdpi/
│   │   │   │       │   │   ├── ic_launcher.png
│   │   │   │       │   │   ├── ic_launcher_foreground.png
│   │   │   │       │   │   └── ic_launcher_round.png
│   │   │   │       │   ├── mipmap-xxhdpi/
│   │   │   │       │   │   ├── ic_launcher.png
│   │   │   │       │   │   ├── ic_launcher_foreground.png
│   │   │   │       │   │   └── ic_launcher_round.png
│   │   │   │       │   ├── mipmap-xxxhdpi/
│   │   │   │       │   │   ├── ic_launcher.png
│   │   │   │       │   │   ├── ic_launcher_foreground.png
│   │   │   │       │   │   └── ic_launcher_round.png
│   │   │   │       │   ├── values/
│   │   │   │       │   │   ├── ic_launcher_background.xml
│   │   │   │       │   │   ├── strings.xml
│   │   │   │       │   │   └── styles.xml
│   │   │   │       │   └── xml/
│   │   │   │       │       └── file_paths.xml
│   │   │   │       └── AndroidManifest.xml
│   │   │   ├── .gitignore
│   │   │   ├── build.gradle
│   │   │   ├── capacitor.build.gradle
│   │   │   └── proguard-rules.pro
│   │   ├── gradle/
│   │   │   └── wrapper/
│   │   │       ├── gradle-wrapper.jar
│   │   │       └── gradle-wrapper.properties
│   │   ├── .gitignore
│   │   ├── build.gradle
│   │   ├── capacitor.settings.gradle
│   │   ├── gradle.properties
│   │   ├── gradlew
│   │   ├── gradlew.bat
│   │   ├── settings.gradle
│   │   └── variables.gradle
│   ├── offline-api/
│   │   ├── books.json
│   │   ├── units-gevurot-hashem.json
│   │   ├── units-kitzur-shulchan-arukh.json
│   │   ├── units-mishnah-berurah.json
│   │   ├── units-mishneh-torah.json
│   │   ├── units-netivot-olam.json
│   │   ├── units-peninei-halakhah.json
│   │   ├── units-sefat-emet.json
│   │   ├── units-sefer-hachinukh.json
│   │   ├── units-shemonah-kevatzim.json
│   │   └── units-shulchan-arukh.json
│   ├── scripts/
│   │   ├── build-icons.py  # Writes the Android launcher icons and splash screens from static/icons/icon-512.png.
│   │   └── build-web.mjs
│   ├── src/
│   │   ├── app-link.js
│   │   ├── google-shim.js
│   │   ├── native.js
│   │   ├── reminders.js
│   │   ├── share-file.js
│   │   ├── update-section.js
│   │   └── update.js
│   ├── tests/
│   │   ├── app-link.test.js
│   │   ├── device-answer.test.js
│   │   ├── google-shim.test.js
│   │   ├── reminders.test.js
│   │   ├── run-device-search.mjs
│   │   ├── share-file.test.js
│   │   └── update.test.js
│   ├── .gitignore
│   ├── capacitor.config.json
│   ├── package-lock.json
│   └── package.json
├── scripts/
│   ├── build_calendar.py       # Write ``static/calendar/<cycle>.json`` and ``cycles.json``: the cycles and their days.
│   ├── build_daily.mjs
│   ├── build_daily_window.py   # Write ``static/daily/<cycle>.json``: the next weeks of each daily cycle, with their pages.
│   ├── build_dataset.py        # Build the local datasets used by the app.
│   ├── build_english.py        # Build the English translations the reader lays over a book's Hebrew.
│   ├── build_first_pages.py    # Write ``static/first-pages/<book>.json``: the first page of every book, shipped with the page.
│   ├── build_library.py        # Write ``static/library.json``: every readable book and its units, shipped with the page.
│   ├── build_offline_api.py    # Write the answers the Android app gives for the book and unit lists with no server.
│   ├── build_offline_sizes.py  # Write ``static/offline/sizes.json``: how much saving each book takes.
│   ├── catalog.json
│   ├── check_shared_files.py   # Check the files these sibling apps copy from one another for drift.
│   ├── fetch_periods.py        # Give each catalog book the period it was written in, for the library's grouping by time.
│   └── gen_tree.py             # Generate or check the annotated repository tree used in the docs.
├── static/
│   ├── .well-known/
│   │   └── assetlinks.json
│   ├── calendar/
│   │   ├── arukh-hashulchan.json
│   │   ├── chafetz-chaim.json
│   │   ├── cycles.json
│   │   ├── dirshu-daf-halacha.json
│   │   ├── kitzur-shulchan-arukh.json
│   │   ├── rambam-1.json
│   │   ├── rambam-3.json
│   │   ├── sefer-hamitzvot.json
│   │   ├── shemirat-halashon.json
│   │   └── tanya-yomi.json
│   ├── daily/
│   │   ├── arukh-hashulchan.json
│   │   ├── chafetz-chaim.json
│   │   ├── dirshu-daf-halacha.json
│   │   ├── kitzur-shulchan-arukh.json
│   │   ├── rambam-1.json
│   │   ├── rambam-3.json
│   │   ├── sefer-hamitzvot.json
│   │   ├── shemirat-halashon.json
│   │   └── tanya-yomi.json
│   ├── first-pages/
│   │   ├── abudarham.json
│   │   ├── agra-dekala.json
│   │   ├── ahavat-chesed.json
│   │   ├── ahavat-david.json
│   │   ├── ahavat-yisrael.json
│   │   ├── akeidat-yitzchak.json
│   │   ├── arukh-hashulchan.json
│   │   ├── arvei-nachal.json
│   │   ├── ateret-zekenim.json
│   │   ├── avodat-hakodesh.json
│   │   ├── avodat-yisrael.json
│   │   ├── baal-shem-tov.json
│   │   ├── bach.json
│   │   ├── baer-hetev.json
│   │   ├── bat-ayin.json
│   │   ├── be-er-hagolah.json
│   │   ├── bechinat-olam.json
│   │   ├── bedek-habayit-on-torat-habayit-haarokh.json
│   │   ├── bedikat-hasakin.json
│   │   ├── beer-hagolah.json
│   │   ├── beer-mayim-chaim-on-chafetz-chaim.json
│   │   ├── beit-aharon.json
│   │   ├── beit-elohim.json
│   │   ├── beit-meir.json
│   │   ├── beit-shmuel.json
│   │   ├── beit-yisrael-ruzhin.json
│   │   ├── beit-yosef.json
│   │   ├── ben-porat-yosef.json
│   │   ├── bepardes-hachasidut-vehakabbalah.json
│   │   ├── beur-hagra.json
│   │   ├── binat-adam.json
│   │   ├── biur-halacha.json
│   │   ├── bnei-machshava-tova.json
│   │   ├── bnei-yissaschar.json
│   │   ├── brit-olam-on-sefer-chasidim.json
│   │   ├── chafetz-chaim.json
│   │   ├── chanah-ariel.json
│   │   ├── chatam-sofer-sa.json
│   │   ├── chayei-adam.json
│   │   ├── chayei-moharan.json
│   │   ├── chayyim-vachesed.json
│   │   ├── chelkat-mechokek.json
│   │   ├── cheshbon-hanefesh.json
│   │   ├── chiddushei-harim-on-torah.json
│   │   ├── chok-yaakov.json
│   │   ├── chokhmat-adam.json
│   │   ├── chokhmat-shlomo-sa.json
│   │   ├── commentary-on-sefer-hamitzvot-of-rasag.json
│   │   ├── dagul-merevava.json
│   │   ├── darkhei-moshe.json
│   │   ├── darkhei-yesharim.json
│   │   ├── davar-beitto.json
│   │   ├── degel-machaneh-ephraim.json
│   │   ├── derashat-shabbat-hagadol.json
│   │   ├── derashot-haran.json
│   │   ├── derekh-hashem.json
│   │   ├── derekh-mitzvotekha.json
│   │   ├── derush-al-hatorah.json
│   │   ├── divrei-chalomot.json
│   │   ├── divrei-emet.json
│   │   ├── divrei-soferim.json
│   │   ├── dover-tzedek.json
│   │   ├── drashot-maharal.json
│   │   ├── drisha.json
│   │   ├── duties-of-the-heart.json
│   │   ├── eight-chapters.json
│   │   ├── eliyah-rabbah.json
│   │   ├── eshel-avraham.json
│   │   ├── essay-on-fundamentals.json
│   │   ├── et-haochel.json
│   │   ├── ezer-mikodesh.json
│   │   ├── geder-olam.json
│   │   ├── gevurat-anashim.json
│   │   ├── gevurot-hashem.json
│   │   ├── guide-for-the-perplexed.json
│   │   ├── haagur.json
│   │   ├── haamek-sheilah-on-sheiltot-drav-achai-gaon.json
│   │   ├── haemunot-vehadeot.json
│   │   ├── haggahot-chadashot-on-sefer-mitzvot-katan.json
│   │   ├── haggahot-imrei-barukh.json
│   │   ├── haggahot-of-radal-on-sefer-haparnas.json
│   │   ├── haggahot-rabbeinu-peretz-on-sefer-mitzvot-katan.json
│   │   ├── hahalakhah-kochah-vetafkidah.json
│   │   ├── hakhsharat-haavrekhim.json
│   │   ├── hasagot-haraavad.json
│   │   ├── hasagot-haramban-on-sefer-hamitzvot.json
│   │   ├── horeb.json
│   │   ├── iggeret-hagra.json
│   │   ├── iggeret-haramban.json
│   │   ├── imrei-binah.json
│   │   ├── imrei-shefer.json
│   │   ├── irin-kadishin-tinyana.json
│   │   ├── irin-kadishin-tlitaa.json
│   │   ├── irin-kadishin.json
│   │   ├── issur-veheter-haarokh.json
│   │   ├── issur-veheter-lerashi.json
│   │   ├── issur-vheter-lrabbeinu-yerucham.json
│   │   ├── kad-hakemach.json
│   │   ├── kaf-achat.json
│   │   ├── kaf-hachayim.json
│   │   ├── kav-hayashar.json
│   │   ├── kedushat-levi.json
│   │   ├── kereti.json
│   │   ├── keset-hasofer.json
│   │   ├── kesher-gudal.json
│   │   ├── kessef-hakodashim.json
│   │   ├── kessef-mishneh.json
│   │   ├── ketzot-hachoshen.json
│   │   ├── kinaat-sofrim-on-sefer-hamitzvot.json
│   │   ├── kiryat-sefer.json
│   │   ├── kitzur-sefer-haredim-of-rabbi-elazar-azcari.json
│   │   ├── kitzur-shulchan-arukh.json
│   │   ├── kol-bo.json
│   │   ├── kol-hator.json
│   │   ├── kometz-haminchah.json
│   │   ├── kuntres-chovat-hashemirah.json
│   │   ├── kuntres-sefat-tamim.json
│   │   ├── lechem-mishneh.json
│   │   ├── leket-yosher.json
│   │   ├── lenevukhei-hador.json
│   │   ├── letter-from-ramban-to-his-son.json
│   │   ├── letter-to-the-ten-lost-tribes-of-israel.json
│   │   ├── levushei-serad.json
│   │   ├── likkutei-etzot.json
│   │   ├── likkutei-hapardes.json
│   │   ├── likkutei-torah.json
│   │   ├── likutei-moharan.json
│   │   ├── ma-alot-hamiddot.json
│   │   ├── ma-amar-torat-habayit.json
│   │   ├── ma-amar-tzipita-leyeshuah.json
│   │   ├── maamar-hador.json
│   │   ├── maaseh-rav.json
│   │   ├── machshavot-charutz.json
│   │   ├── machzor-vitry.json
│   │   ├── magen-avraham.json
│   │   ├── maggid-devarav-leyaakov.json
│   │   ├── maggid-mishneh.json
│   │   ├── maor-vashemesh.json
│   │   ├── marganita-tava-on-sefer-hamitzvot.json
│   │   ├── mateh-efrayim.json
│   │   ├── mateh-yehonatan.json
│   │   ├── matteh-dan.json
│   │   ├── megillat-esther-on-sefer-hamitzvot.json
│   │   ├── mei-hashiloach.json
│   │   ├── meirat-einayim.json
│   │   ├── mekor-mayim-chayim-on-baal-shem-tov.json
│   │   ├── menorat-hamaor.json
│   │   ├── meor-einayim.json
│   │   ├── meshiv-hataanah.json
│   │   ├── meshiv-tzedek.json
│   │   ├── mesillat-yesharim.json
│   │   ├── mevo-hashearim.json
│   │   ├── midbar-shur.json
│   │   ├── middot-haraayah.json
│   │   ├── midrash-haittamari.json
│   │   ├── midrash-pinchas.json
│   │   ├── migdal-oz.json
│   │   ├── minchat-chinukh.json
│   │   ├── minchat-kenaot.json
│   │   ├── mishmeret-habayit-on-torat-habayit-haaroch.json
│   │   ├── mishnah-berurah.json
│   │   ├── mishneh-lamelech.json
│   │   ├── mishneh-torah.json
│   │   ├── mivchar-hapeninim.json
│   │   ├── moreh-beetzba.json
│   │   ├── musar-avikha.json
│   │   ├── nefesh-hachayim.json
│   │   ├── nehar-misrayim.json
│   │   ├── ner-mitzvah.json
│   │   ├── netiv-chayim.json
│   │   ├── netiv-chesed-on-ahavat-chesed.json
│   │   ├── netivot-beurim.json
│   │   ├── netivot-hidushim.json
│   │   ├── netivot-olam.json
│   │   ├── netzach-yisrael.json
│   │   ├── nineteen-letters.json
│   │   ├── nishmat-adam.json
│   │   ├── noam-elimelekh.json
│   │   ├── od-yosef-chai-halakhot.json
│   │   ├── ohev-yisrael.json
│   │   ├── ohr-hameir.json
│   │   ├── ohr-hashem.json
│   │   ├── ohr-lashamayim.json
│   │   ├── ohr-sameach.json
│   │   ├── ohr-zarua-latzadik.json
│   │   ├── ohr-zarua.json
│   │   ├── olat-reiyah.json
│   │   ├── orchot-chaim-l-harosh.json
│   │   ├── orchot-tzadikim.json
│   │   ├── orot-hakodesh.json
│   │   ├── orot-hateshuvah.json
│   │   ├── orot-hatorah.json
│   │   ├── orot.json
│   │   ├── parashat-derakhim.json
│   │   ├── pele-yoetz.json
│   │   ├── peleti.json
│   │   ├── peninei-halakhah.json
│   │   ├── peri-haaretz.json
│   │   ├── peri-tzadik.json
│   │   ├── perush-kadmon-on-sefer-chasidim.json
│   │   ├── pitchei-teshuva.json
│   │   ├── poked-akarim.json
│   │   ├── prisha.json
│   │   ├── publishers-haggahot-on-sefer-haparnas.json
│   │   ├── rabbi-akiva-eiger-sa.json
│   │   ├── resisei-layla.json
│   │   ├── sansan-leyair.json
│   │   ├── seder-hayom.json
│   │   ├── seder-troyes.json
│   │   ├── sefat-emet.json
│   │   ├── sefer-chasidim.json
│   │   ├── sefer-hachaim.json
│   │   ├── sefer-hachinukh.json
│   │   ├── sefer-haikkarim.json
│   │   ├── sefer-haitim.json
│   │   ├── sefer-hamachkim.json
│   │   ├── sefer-hamakhria.json
│   │   ├── sefer-hamelitzah.json
│   │   ├── sefer-hamiddot.json
│   │   ├── sefer-hamitzvot-of-rasag.json
│   │   ├── sefer-hamitzvot.json
│   │   ├── sefer-haorah.json
│   │   ├── sefer-haparnas.json
│   │   ├── sefer-haterumah.json
│   │   ├── sefer-hayashar.json
│   │   ├── sefer-hayirah.json
│   │   ├── sefer-mitzvot-gadol.json
│   │   ├── sefer-mitzvot-katan.json
│   │   ├── sefer-yereim.json
│   │   ├── shaar-hamayim-haaroch.json
│   │   ├── shaar-hamayim-hakatzar.json
│   │   ├── shaarei-avodah.json
│   │   ├── shaarei-ephraim.json
│   │   ├── shaarei-hayichud-veemunah.json
│   │   ├── shaarei-teshuvah-sa.json
│   │   ├── shabbat-haaretz.json
│   │   ├── shakh.json
│   │   ├── sheilat-shalom-on-sheiltot-drav-achai-gaon.json
│   │   ├── sheiltot-drav-achai-gaon.json
│   │   ├── shekel-hakodesh.json
│   │   ├── shem-mishmuel.json
│   │   ├── shemirat-halashon.json
│   │   ├── shenei-luchot-haberit.json
│   │   ├── shev-shmateta.json
│   │   ├── shevet-musar.json
│   │   ├── shibbolei-haleket.json
│   │   ├── shivchei-habesht.json
│   │   ├── shivchei-haran.json
│   │   ├── shomer-yisrael.json
│   │   ├── shulchan-arukh.json
│   │   ├── shulchan-shel-arba.json
│   │   ├── sichat-malakhei-hasharet.json
│   │   ├── sichat-shedim.json
│   │   ├── sichot-haran.json
│   │   ├── siddur-rashi.json
│   │   ├── sidduro-shel-shabbat.json
│   │   ├── simlah-chadashah.json
│   │   ├── sippurei-maasiyot.json
│   │   ├── sod-yesharim.json
│   │   ├── taamei-haminhagim.json
│   │   ├── takanat-hashavin.json
│   │   ├── tanya.json
│   │   ├── tashbetz-katan.json
│   │   ├── the-sabbath-epistle.json
│   │   ├── the-wars-of-the-lord.json
│   │   ├── tiferet-shlomo.json
│   │   ├── tiferet-yisrael-yd.json
│   │   ├── tiferet-yisrael.json
│   │   ├── toafot-reem.json
│   │   ├── toldot-yaakov-yosef.json
│   │   ├── tomer-devorah.json
│   │   ├── torah-ohr.json
│   │   ├── torat-habayit-haaroch.json
│   │   ├── torat-habayit-hakatzar.json
│   │   ├── torat-haolah.json
│   │   ├── torat-hashlamim.json
│   │   ├── tumim.json
│   │   ├── tur.json
│   │   ├── turei-zahav.json
│   │   ├── tzav-vezeruz.json
│   │   ├── tzavaat-harivash.json
│   │   ├── tzidkat-hatzadik.json
│   │   ├── tziporen-shamir.json
│   │   ├── tzofnat-paneach.json
│   │   ├── urim.json
│   │   ├── ya-arot-devash-ii.json
│   │   ├── yad-avraham.json
│   │   ├── yad-ephraim.json
│   │   ├── yakar-mipaz.json
│   │   ├── yesod-hateshuvah.json
│   │   ├── yesod-hayirah.json
│   │   ├── yesod-mora-vesod-hatorah.json
│   │   ├── yesod-veshoresh-haavodah.json
│   │   ├── yismach-moshe.json
│   │   ├── yisrael-kedoshim.json
│   │   ├── yosef-beseder.json
│   │   ├── yosher-divrei-emet.json
│   │   ├── zera-kodesh.json
│   │   └── zohar-harakia.json
│   ├── fonts/
│   │   ├── 145bb454ae2ecea6.woff2
│   │   ├── 47fd31b9f82c47e7.woff2
│   │   ├── 49521b7424b7bf05.woff2
│   │   ├── 5de3cdf83e9e77e4.woff2
│   │   ├── OFL-frankruhllibre.txt
│   │   ├── OFL-heebo.txt
│   │   ├── c865f41c1449a848.woff2
│   │   ├── dfc65b566deaa578.woff2
│   │   ├── e48ed53ba920bb79.woff2
│   │   ├── ee611cb35f14bb2f.woff2
│   │   └── fonts.css
│   ├── icons/
│   │   ├── app-icon.png
│   │   ├── apple-touch-icon.png
│   │   ├── icon-192.png
│   │   ├── icon-512.png
│   │   ├── web-192.png
│   │   └── web-512.png
│   ├── offline/
│   │   └── sizes.json
│   ├── vendor/
│   │   └── model-picker/
│   │       ├── browser-ai.js
│   │       ├── chunk-config.js
│   │       ├── main.css
│   │       └── main.js
│   ├── 404.html
│   ├── app.js
│   ├── bookmarks.js
│   ├── config.js
│   ├── device-answer.mjs
│   ├── device-search.mjs
│   ├── drive-sync.js
│   ├── fresh-copy.js
│   ├── guide-lessons.js
│   ├── guide.js
│   ├── i18n.js
│   ├── index.html
│   ├── install-offer.js
│   ├── library.json
│   ├── manifest.json
│   ├── offline-store.js
│   ├── page-name.js
│   ├── privacy.html
│   ├── reader-menu.js
│   ├── reader-steps.js
│   ├── robots.txt
│   ├── saved-first.js
│   ├── saved-search.mjs
│   ├── sitemap.xml
│   ├── styles.css
│   ├── sw.js
│   ├── telemetry.js
│   └── theme.js
├── tests/
│   ├── static/
│   │   ├── bookmarks.test.js
│   │   ├── failure-cause.test.js
│   │   ├── fresh-copy.test.js
│   │   ├── guide-lessons.test.js
│   │   ├── guide.test.js
│   │   ├── install-offer.test.js
│   │   ├── model-name.test.js
│   │   ├── page-name.test.js
│   │   ├── reader-menu.test.js
│   │   ├── reader-steps.test.js
│   │   ├── saved-first.test.js
│   │   ├── saved-search.test.js
│   │   ├── sw.test.js
│   │   └── telemetry.test.js
│   ├── conftest.py                 # Test configuration: every book is enabled, so the API tests can reach them.
│   ├── test_access_log.py          # Tests for app/access_log.py: visitors' details stay out of the access log.
│   ├── test_ai.py                  # Tests for app/ai.py and POST /api/analyze/prompt -- the optional AI feature.
│   ├── test_body_limit.py          # Tests for app/body_limit.py: the cap on a request's body.
│   ├── test_books.py               # Tests for app/books.py: the book registry, configuration, and lazy loading.
│   ├── test_build_calendar.py      # Tests for scripts/build_calendar.py: the calendar months shipped with the page.
│   ├── test_build_daily_window.py  # Tests for scripts/build_daily_window.py: the daily cycles' next weeks, shipped with the page.
│   ├── test_build_dataset.py       # Tests for scripts/build_dataset.py: the pure helpers, not the network fetches.
│   ├── test_build_english.py       # Tests for scripts/build_english.py, on synthetic data (no network).
│   ├── test_build_first_pages.py   # Tests for scripts/build_first_pages.py: the first page of each book, shipped with the page.
│   ├── test_build_library.py       # Tests for scripts/build_library.py: the book list shipped with the page.
│   ├── test_check_shared_files.py  # Tests for scripts/check_shared_files.py: drift between the files the sibling apps share.
│   ├── test_citation.py            # Tests for app/citation.py: ref packing and the folio citation scheme.
│   ├── test_client_errors.py       # Tests for app/client_errors.py: the log line written for a browser's error report.
│   ├── test_corpus.py              # Tests for app/corpus.py: the compact word index.
│   ├── test_cors.py                # Which origins other than the API's own may call it from a browser.
│   ├── test_daily.py               # Tests for app/daily.py, against the committed archives and the exported cycles.
│   ├── test_device_search.py       # The search that runs on the device (static/device-search.mjs) answers as the server does.
│   ├── test_english_search.py      # Tests for app/english_search.py and /api/search?lang=en, on a small archive and the real ones.
│   ├── test_feedback.py            # Tests for app/feedback.py and POST /api/feedback.
│   ├── test_fetch_periods.py       # Tests for scripts/fetch_periods.py: the period each book was written in.
│   ├── test_hebrew.py              # Tests for the Hebrew/Aramaic normalization primitives.
│   ├── test_lru.py                 # Tests for app/lru.py: the bounded LRU cache.
│   ├── test_main.py                # Tests for the reading routes in app/main.py, against the committed archives.
│   ├── test_manifest.py            # Tests for static/manifest.json: what the installed app is allowed to do.
│   ├── test_memory_guard.py        # Tests for app/memory_guard.py: the RSS watchdog that evicts before a load.
│   ├── test_offline_sizes.py       # The sizes the settings show before a book is saved (scripts/build_offline_sizes.py).
│   ├── test_operator_token.py      # Tests for app/operator_token.py.
│   ├── test_privacy_page.py        # Tests for static/privacy.html: it names every kind of data the app keeps in the browser.
│   ├── test_process_memory.py      # Tests for app/process_memory.py.
│   ├── test_rate_limit.py          # Tests for app/rate_limit.py: per-client token buckets for the API.
│   ├── test_read_search.py         # Tests for app/read_search.py, against archives written by scripts/build_dataset.py.
│   ├── test_read_store.py          # Tests for app/read_store.py, against archives written by scripts/build_dataset.py.
│   ├── test_reader.py              # Tests for app/reader.py: shaping a page for reading.
│   ├── test_search.py              # Tests for the corpus, matching logic, and API -- against the real committed corpus rather than a fixture, the same way פסוק לשם's tests do.
│   ├── test_static_page.py         # Tests for the page's stylesheet and strings: a readable header, a message for each failure.
│   └── test_translation_store.py   # Tests for app/translation_store.py, on archives written as scripts/build_english.py does.
├── .env.example
├── .gitignore
├── .gitmodules
├── AGENTS.md
├── CLAUDE.md
├── Dockerfile
├── GEMINI.md
├── LICENSE
├── README.md             # הלך ורוח (Helech va-Ruach) — search and study halakhah, mussar and Jewish thought
├── SECURITY.md
├── ai-config.toml
├── pyproject.toml
├── pytest.ini
├── render.yaml
├── requirements-dev.txt
├── requirements.txt
├── shared-files.sha256
└── vercel.json
```
<!-- END GENERATED TREE -->
