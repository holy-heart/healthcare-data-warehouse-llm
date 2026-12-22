import re

import preparer_verification_oracle as pv

from entrepot_hospitalier.base import BaseLocale, instructions


def test_le_fichier_unique_donne_le_resultat_attendu():
    """On rejoue sa partie SQL dans DuckDB ; le PL/SQL, lui, attend une vraie base Oracle."""
    texte = pv.composer()
    debut, fin = texte.index("CREATE OR REPLACE PACKAGE pkg_texte"), texte.index("CREATE TABLE dim_geographie")
    plsql = texte[debut:fin]
    assert len(re.findall(r"^/\s*$", plsql, re.M)) == 5
    base = BaseLocale()
    for i in instructions(re.sub(r"^SET .*$", "", texte[:debut] + texte[fin:], flags=re.M)):
        if i != "COMMIT":
            resultat = base.cnx.execute(base.traduire(i.replace(" FROM dual", "")))
    assert resultat.fetchall() == [("IDENTIQUE",)]
