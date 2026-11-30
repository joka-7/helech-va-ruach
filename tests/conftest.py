"""Test configuration: every book is enabled, so the API tests can reach them."""

import os

# Set before app.main is imported (it builds its BookLibrary from this at import).
os.environ["ENABLED_BOOKS"] = (
    "kitzur-shulchan-arukh,shulchan-arukh,mishneh-torah,tur,arukh-hashulchan,"
    "mesillat-yesharim,kuzari,mishnah-berurah,duties-of-the-heart,nefesh-hachayim,orot,"
    "shemirat-halashon,orchot-tzadikim"
)
