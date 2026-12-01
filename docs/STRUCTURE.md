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
│   │   ├── ci.yml
│   │   └── security.yml
│   ├── copilot-instructions.md
│   └── dependabot.yml
├── app/
│   ├── ai.py              # AI-assisted analysis: the prompt for finding connections across search results.
│   ├── books.py           # The books the app can search, which are enabled, and which are loaded.
│   ├── citation.py        # Where a passage sits in its book, and how that location is cited.
│   ├── corpus.py          # Loading and indexing the Talmud corpus.
│   ├── daily.py           # Daily study: what the worldwide cycles reach on a date, mapped onto this app's books.
│   ├── hebrew.py          # Hebrew/Aramaic text normalization primitives.
│   ├── main.py            # FastAPI application.
│   ├── process_memory.py  # How much memory the server process is using, read from Linux's /proc.
│   ├── read_search.py     # Searching inside one readable book, by scanning its pages.
│   ├── read_store.py      # The reading archives: every book, one zip each, read a page at a time.
│   ├── reader.py          # Shaping one page of a book for reading: its text, its citation and where to go next.
│   └── search.py          # Talmud search: exact word, attached-prefix, exact phrase, and KWIC context.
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
│   │   ├── baalei-hanefesh.zip
│   │   ├── bach.zip
│   │   ├── baer-hetev.zip
│   │   ├── bat-ayin.zip
│   │   ├── be-er-hagolah.zip
│   │   ├── bechinat-olam.zip
│   │   ├── bedek-habayit-on-torat-habayit-haarokh.zip
│   │   ├── bedikat-hasakin.zip
│   │   ├── beer-hagolah.zip
│   │   ├── beer-mayim-chaim-on-chafetz-chaim.zip
│   │   ├── beer-mayim-chaim.zip
│   │   ├── beit-aharon.zip
│   │   ├── beit-elohim.zip
│   │   ├── beit-meir.zip
│   │   ├── beit-shmuel.zip
│   │   ├── beit-yaakov-on-torah.zip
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
│   │   ├── care-of-the-critically-ill.zip
│   │   ├── chafetz-chaim.zip
│   │   ├── chanah-ariel.zip
│   │   ├── chatam-sofer-sa.zip
│   │   ├── chayei-adam.zip
│   │   ├── chayei-moharan.zip
│   │   ├── chayyim-vachesed.zip
│   │   ├── chelkat-mechokek.zip
│   │   ├── cheshbon-hanefesh.zip
│   │   ├── chiddushei-harim-on-torah.zip
│   │   ├── chiddushei-hilkhot-niddah.zip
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
│   │   ├── derekh-hamelekh.zip
│   │   ├── derekh-hashem.zip
│   │   ├── derekh-mitzvotekha.zip
│   │   ├── derush-al-hatorah.zip
│   │   ├── derush-chiddushei-halevanah.zip
│   │   ├── dina-degarmei.zip
│   │   ├── divrei-chalomot.zip
│   │   ├── divrei-emet.zip
│   │   ├── divrei-soferim.zip
│   │   ├── dover-tzedek.zip
│   │   ├── drashot-maharal.zip
│   │   ├── drisha.zip
│   │   ├── duties-of-the-heart.zip
│   │   ├── eight-chapters.zip
│   │   ├── ein-hatekhelet.zip
│   │   ├── ein-yosef-on-sefer-hamitzvot.zip
│   │   ├── eliyah-rabbah.zip
│   │   ├── esh-kodesh.zip
│   │   ├── eshel-avraham.zip
│   │   ├── essay-on-fundamentals.zip
│   │   ├── et-haochel.zip
│   │   ├── ezer-mikodesh.zip
│   │   ├── geder-olam.zip
│   │   ├── gevurat-anashim.zip
│   │   ├── gevurot-hashem.zip
│   │   ├── ginzei-mitzrayim-hilkhot-sefer-torah.zip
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
│   │   ├── hilkhot-niddah-of-the-ramban.zip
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
│   │   ├── ketonet-pasim.zip
│   │   ├── ketzot-hachoshen.zip
│   │   ├── kinaat-sofrim-on-sefer-hamitzvot.zip
│   │   ├── kiryat-sefer.zip
│   │   ├── kitzur-sefer-haredim-of-rabbi-elazar-azcari.zip
│   │   ├── kitzur-shulchan-arukh.zip
│   │   ├── kol-bo.zip
│   │   ├── kol-hator.zip
│   │   ├── kometz-haminchah.zip
│   │   ├── kuntres-chovat-hashemirah.zip
│   │   ├── kuntres-hahitpaalut.zip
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
│   │   ├── likutei-halakhot.zip
│   │   ├── likutei-moharan.zip
│   │   ├── likutei-tefilot.zip
│   │   ├── ma-alot-hamiddot.zip
│   │   ├── ma-amar-al-yishmael.zip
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
│   │   ├── mareh-yechezkel-on-torah.zip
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
│   │   ├── ohr-yisrael.zip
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
│   │   ├── peninei-halakhah-berakhot.zip
│   │   ├── peninei-halakhah-days-of-awe.zip
│   │   ├── peninei-halakhah-emunah-umitzvoteha.zip
│   │   ├── peninei-halakhah-family-purity.zip
│   │   ├── peninei-halakhah-family.zip
│   │   ├── peninei-halakhah-festivals.zip
│   │   ├── peninei-halakhah-giyur.zip
│   │   ├── peninei-halakhah-kashrut.zip
│   │   ├── peninei-halakhah-likkutim-i.zip
│   │   ├── peninei-halakhah-likkutim-ii.zip
│   │   ├── peninei-halakhah-pesach.zip
│   │   ├── peninei-halakhah-prayer.zip
│   │   ├── peninei-halakhah-shabbat.zip
│   │   ├── peninei-halakhah-shemitah-and-yovel.zip
│   │   ├── peninei-halakhah-simchat-habayit-uvirkhato.zip
│   │   ├── peninei-halakhah-sukkot.zip
│   │   ├── peninei-halakhah-the-nation-and-the-land.zip
│   │   ├── peninei-halakhah-womens-prayer.zip
│   │   ├── peninei-halakhah-zemanim.zip
│   │   ├── peninei-halakhah.zip
│   │   ├── peri-haaretz.zip
│   │   ├── peri-tzadik.zip
│   │   ├── perush-kadmon-on-sefer-chasidim.zip
│   │   ├── piskei-challah.zip
│   │   ├── pitchei-teshuva.zip
│   │   ├── poked-akarim.zip
│   │   ├── prisha.zip
│   │   ├── ptil-tekhelet.zip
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
│   │   ├── sefer-hahiggayon.zip
│   │   ├── sefer-haikkarim.zip
│   │   ├── sefer-haitim.zip
│   │   ├── sefer-hamachkim.zip
│   │   ├── sefer-hamakhria.zip
│   │   ├── sefer-hamelitzah.zip
│   │   ├── sefer-hamiddot.zip
│   │   ├── sefer-hamitzvot-hakatzar.zip
│   │   ├── sefer-hamitzvot-of-rasag.zip
│   │   ├── sefer-hamitzvot.zip
│   │   ├── sefer-haorah.zip
│   │   ├── sefer-haparnas.zip
│   │   ├── sefer-haterumah.zip
│   │   ├── sefer-hayashar.zip
│   │   ├── sefer-hayirah.zip
│   │   ├── sefer-mitzvot-gadol.zip
│   │   ├── sefer-mitzvot-katan.zip
│   │   ├── sefer-puah.zip
│   │   ├── sefer-yereim.zip
│   │   ├── sela-hamachlakot-on-baalei-hanefesh.zip
│   │   ├── sha-ar-hagemul-of-the-ramban.zip
│   │   ├── sha-arei-teshuvah.zip
│   │   ├── shaar-haemunah-veyesod-hachasidut.zip
│   │   ├── shaar-hamayim-haaroch.zip
│   │   ├── shaar-hamayim-hakatzar.zip
│   │   ├── shaarei-avodah.zip
│   │   ├── shaarei-ephraim.zip
│   │   ├── shaarei-hayichud-veemunah.zip
│   │   ├── shaarei-teshuvah-sa.zip
│   │   ├── shabbat-haaretz.zip
│   │   ├── shakh.zip
│   │   ├── shaleach-teshalach.zip
│   │   ├── she-is-life-halakha-and-women-at-lifes-crossroads.zip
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
│   │   ├── sources-and-references-on-likkutei-torah.zip
│   │   ├── sources-and-references-on-torah-ohr.zip
│   │   ├── taamei-haminhagim.zip
│   │   ├── takanat-hashavin.zip
│   │   ├── tanya.zip
│   │   ├── tashbetz-katan.zip
│   │   ├── tenai-benissuin-uveget.zip
│   │   ├── the-gate-of-unity.zip
│   │   ├── the-improvement-of-the-moral-qualities.zip
│   │   ├── the-sabbath-epistle.zip
│   │   ├── the-third-beit-hamikdash.zip
│   │   ├── the-wars-of-the-lord.zip
│   │   ├── tiferet-shlomo.zip
│   │   ├── tiferet-yisrael-yd.zip
│   │   ├── tiferet-yisrael.zip
│   │   ├── tiferet-yosef.zip
│   │   ├── toafot-reem.zip
│   │   ├── toldot-yaakov-yosef.zip
│   │   ├── tomer-devorah.zip
│   │   ├── torah-ohr.zip
│   │   ├── torat-haadam.zip
│   │   ├── torat-habayit-haaroch.zip
│   │   ├── torat-habayit-hakatzar.zip
│   │   ├── torat-hahiggayon-bahalakhah.zip
│   │   ├── torat-haolah.zip
│   │   ├── torat-hashlamim.zip
│   │   ├── treasures-hidden-in-the-sand.zip
│   │   ├── treatise-on-logic.zip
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
│   ├── chokhmat-adam.json.gz
│   ├── daily-hebcal.json.gz
│   ├── duties-of-the-heart.json.gz
│   ├── gevurot-hashem.json.gz
│   ├── guide-for-the-perplexed.json.gz
│   ├── horeb.json.gz
│   ├── kitzur-shulchan-arukh.json.gz
│   ├── kuzari.json.gz
│   ├── lenevukhei-hador.json.gz
│   ├── maamar-hador.json.gz
│   ├── menorat-hamaor.json.gz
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
│   ├── pele-yoetz.json.gz
│   ├── peninei-halakhah.json.gz
│   ├── periods.json
│   ├── sefat-emet.json.gz
│   ├── sefer-hachinukh.json.gz
│   ├── sefer-haikkarim.json.gz
│   ├── shemirat-halashon.json.gz
│   ├── shemonah-kevatzim.json.gz
│   ├── shenei-luchot-haberit.json.gz
│   ├── shulchan-arukh.json.gz
│   ├── tanya.json.gz
│   └── tur.json.gz
├── docs/
│   ├── HLD.md
│   ├── LLD.md
│   └── STRUCTURE.md
├── frontend/
│   ├── src/
│   │   ├── browserAi.ts
│   │   └── main.tsx
│   ├── .gitignore
│   ├── .prettierrc
│   ├── README.md          # frontend/
│   ├── eslint.config.js
│   ├── package-lock.json
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts
├── node_modules/
│   ├── @hebcal/
│   │   ├── core/
│   │   │   ├── po/
│   │   │   │   ├── ashkenazi.po
│   │   │   │   ├── he-x-NoNikud.po
│   │   │   │   └── he.po
│   │   │   ├── LICENSE
│   │   │   ├── README.md     # @hebcal/core
│   │   │   └── package.json
│   │   ├── hdate/
│   │   │   ├── po/
│   │   │   │   ├── ashkenazi.po
│   │   │   │   └── he.po
│   │   │   ├── LICENSE
│   │   │   ├── README.md     # @hebcal/hdate
│   │   │   └── package.json
│   │   ├── learning/
│   │   │   ├── po/
│   │   │   │   ├── ashkenazi.po
│   │   │   │   └── he.po
│   │   │   ├── LICENSE
│   │   │   ├── README.md     # @hebcal/learning
│   │   │   └── package.json
│   │   └── noaa/
│   │       ├── LICENSE
│   │       ├── README.md     # @hebcal/noaa
│   │       └── package.json
│   ├── quick-lru/
│   │   ├── index.d.ts
│   │   ├── index.js
│   │   ├── license
│   │   ├── package.json
│   │   └── readme.md
│   ├── temporal-polyfill/
│   │   ├── chunks/
│   │   │   ├── apiHelpers.js
│   │   │   ├── classApi-basic.js
│   │   │   ├── classApi-full.js
│   │   │   ├── classApi.js
│   │   │   ├── exoticCalendars-utils.js
│   │   │   ├── exoticCalendars.js
│   │   │   ├── funcApi-native.d.ts
│   │   │   ├── funcApi-native.js
│   │   │   ├── funcApi-shim.js
│   │   │   ├── funcApi.d.ts
│   │   │   ├── funcApi.js
│   │   │   ├── internal.d.ts
│   │   │   ├── internal.js
│   │   │   └── root.js
│   │   ├── fns/
│   │   │   ├── Calendar.d.ts
│   │   │   ├── Calendar.js
│   │   │   ├── Duration.d.ts
│   │   │   ├── Duration.js
│   │   │   ├── Instant.d.ts
│   │   │   ├── Instant.js
│   │   │   ├── Now.d.ts
│   │   │   ├── Now.js
│   │   │   ├── PlainDate.d.ts
│   │   │   ├── PlainDate.js
│   │   │   ├── PlainDateTime.d.ts
│   │   │   ├── PlainDateTime.js
│   │   │   ├── PlainMonthDay.d.ts
│   │   │   ├── PlainMonthDay.js
│   │   │   ├── PlainTime.d.ts
│   │   │   ├── PlainTime.js
│   │   │   ├── PlainYearMonth.d.ts
│   │   │   ├── PlainYearMonth.js
│   │   │   ├── ZonedDateTime.d.ts
│   │   │   ├── ZonedDateTime.js
│   │   │   ├── index.d.ts
│   │   │   └── index.js
│   │   ├── full/
│   │   │   ├── global.d.ts
│   │   │   ├── global.esm.js
│   │   │   ├── global.js
│   │   │   ├── implementation.d.ts
│   │   │   ├── implementation.js
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── shim.d.ts
│   │   │   └── shim.js
│   │   ├── types/
│   │   │   ├── global.d.ts
│   │   │   └── global.js
│   │   ├── LICENSE
│   │   ├── README.md            # temporal-polyfill
│   │   ├── global.d.ts
│   │   ├── global.esm.js
│   │   ├── global.js
│   │   ├── implementation.d.ts
│   │   ├── implementation.js
│   │   ├── index.d.ts
│   │   ├── index.js
│   │   ├── package.json
│   │   ├── shim.d.ts
│   │   └── shim.js
│   ├── temporal-spec/
│   │   ├── LICENSE
│   │   ├── README.md     # temporal-spec
│   │   ├── global.d.ts
│   │   ├── global.js
│   │   ├── index.d.ts
│   │   ├── index.js
│   │   └── package.json
│   ├── temporal-utils/
│   │   ├── LICENSE
│   │   ├── README.md     # temporal-utils
│   │   └── package.json
│   └── .package-lock.json
├── scripts/
│   ├── build_calendar.py  # Write ``static/calendar/<cycle>.json``: each daily-study cycle's days, shipped with the page.
│   ├── build_daily.mjs
│   ├── build_dataset.py   # Build the local datasets used by the app.
│   ├── catalog.json
│   ├── fetch_periods.py   # Give each catalog book the period it was written in, for the library's grouping by time.
│   └── gen_tree.py        # Generate or check the annotated repository tree used in the docs.
├── static/
│   ├── calendar/
│   │   ├── arukh-hashulchan.json
│   │   ├── chafetz-chaim.json
│   │   ├── dirshu-daf-halacha.json
│   │   ├── kitzur-shulchan-arukh.json
│   │   ├── rambam-1.json
│   │   ├── rambam-3.json
│   │   ├── sefer-hamitzvot.json
│   │   └── shemirat-halashon.json
│   ├── icons/
│   │   ├── app-icon.png
│   │   ├── apple-touch-icon.png
│   │   ├── icon-192.png
│   │   └── icon-512.png
│   ├── vendor/
│   │   └── model-picker/
│   │       ├── browser-ai.js
│   │       ├── chunk-config.js
│   │       ├── main.css
│   │       └── main.js
│   ├── app.js
│   ├── config.js
│   ├── i18n.js
│   ├── index.html
│   ├── manifest.json
│   ├── privacy.html
│   ├── styles.css
│   └── sw.js
├── tests/
│   ├── conftest.py             # Test configuration: every book is enabled, so the API tests can reach them.
│   ├── test_ai.py              # Tests for app/ai.py and POST /api/analyze/prompt -- the optional AI feature.
│   ├── test_books.py           # Tests for app/books.py: the book registry, configuration, and lazy loading.
│   ├── test_build_calendar.py  # Tests for scripts/build_calendar.py: the calendar months shipped with the page.
│   ├── test_build_dataset.py   # Tests for scripts/build_dataset.py: the pure helpers, not the network fetches.
│   ├── test_citation.py        # Tests for app/citation.py: ref packing and the folio citation scheme.
│   ├── test_corpus.py          # Tests for app/corpus.py: the compact word index.
│   ├── test_daily.py           # Tests for app/daily.py, against the committed archives and the exported cycles.
│   ├── test_fetch_periods.py   # Tests for scripts/fetch_periods.py: the period each book was written in.
│   ├── test_hebrew.py          # Tests for the Hebrew/Aramaic normalization primitives.
│   ├── test_main.py            # Tests for the reading routes in app/main.py, against the committed archives.
│   ├── test_manifest.py        # Tests for static/manifest.json: what the installed app is allowed to do.
│   ├── test_process_memory.py  # Tests for app/process_memory.py.
│   ├── test_read_search.py     # Tests for app/read_search.py, against archives written by scripts/build_dataset.py.
│   ├── test_read_store.py      # Tests for app/read_store.py, against archives written by scripts/build_dataset.py.
│   ├── test_reader.py          # Tests for app/reader.py: shaping a page for reading.
│   └── test_search.py          # Tests for the corpus, matching logic, and API -- against the real committed corpus rather than a fixture, the same way פסוק לשם's tests do.
├── .gitignore
├── .gitmodules
├── AGENTS.md
├── CLAUDE.md
├── Dockerfile
├── GEMINI.md
├── LICENSE
├── README.md             # הלך ורוח (Helech va-Ruach) — search halakhah, mussar and Jewish thought
├── SECURITY.md
├── ai-config.toml
├── pyproject.toml
├── pytest.ini
├── render.yaml
├── requirements-dev.txt
├── requirements.txt
└── vercel.json
```
<!-- END GENERATED TREE -->
