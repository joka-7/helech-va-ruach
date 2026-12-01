"""Test configuration: every book is enabled, so the API tests can reach them."""

import os

# Set before app.main is imported (it builds its BookLibrary from this at import).
os.environ["ENABLED_BOOKS"] = (
    "kitzur-shulchan-arukh,shulchan-arukh,mishneh-torah,tur,"
    "mesillat-yesharim,kuzari,mishnah-berurah,duties-of-the-heart,nefesh-hachayim,orot,"
    "shemirat-halashon,orchot-tzadikim,"
    "sefer-hachinukh,netivot-olam,horeb,gevurot-hashem,sefer-haikkarim,guide-for-the-perplexed,olat-reiyah,shemonah-kevatzim,midbar-shur,lenevukhei-hador,tanya,sefat-emet,"
    "orot-hakodesh,orot-hateshuvah,orot-hatorah,musar-avikha,middot-haraayah,maamar-hador,"
    "chokhmat-adam,menorat-hamaor,shenei-luchot-haberit,pele-yoetz"
)
