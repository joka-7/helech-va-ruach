"""Test configuration: every book is enabled, so the API tests can reach them."""

import os

# Set before app.main is imported (it builds its BookLibrary from this at import).
os.environ["ENABLED_BOOKS"] = (
    "kitzur-shulchan-arukh,shulchan-arukh,mishneh-torah,tur,"
    "mesillat-yesharim,kuzari,mishnah-berurah,duties-of-the-heart,nefesh-hachayim,orot,"
    "shemirat-halashon,orchot-tzadikim,"
    "sefer-hachinukh,netivot-olam,horeb,gevurot-hashem,sefer-haikkarim,guide-for-the-perplexed,olat-reiyah,shemonah-kevatzim,midbar-shur,lenevukhei-hador,tanya,sefat-emet,"
    "orot-hakodesh,orot-hateshuvah,orot-hatorah,musar-avikha,middot-haraayah,maamar-hador,"
    "peninei-halakhah"
)

# All thirty-one books at once pass the production memory limits; these tests are about the
# API, and the guard has its own tests (test_memory_guard.py, test_books.py).
os.environ["MAX_CACHED_BOOKS"] = "40"
os.environ["MEMORY_SOFT_LIMIT_MB"] = "100000"
os.environ["MEMORY_HARD_LIMIT_MB"] = "200000"

# Every test request comes from the same client; the limit has its own tests.
os.environ["RATE_LIMIT_PER_MINUTE"] = "0"
