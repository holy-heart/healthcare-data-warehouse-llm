import re

import pytest
from conftest import RACINE

from entrepot_hospitalier.texte import jaro_winkler, nettoyer_libelle, nettoyer_telephone, racine_libelle


@pytest.mark.parametrize("brut, attendu", [
    ("  Service de Cardiologie  Sud ", "cardiologie sud"), ("Département d'Hématologie", "hematologie"), ("PÉDIATRIE", "pediatrie"),
    ("Gynécologie - Obstétrique", "gynecologie obstetrique"), ("Centre", "centre"), ("...", None), ("", None), (None, None)])
def test_nettoyer_libelle(brut, attendu):
    assert nettoyer_libelle(brut) == attendu


def test_le_site_n_est_pas_efface():
    assert nettoyer_libelle("Cardiologie Nord") != nettoyer_libelle("Cardiologie Sud")


def test_racine_enleve_seulement_les_numeros_de_fin():
    assert racine_libelle("psychatrie 2") == "psychatrie"
    assert racine_libelle("cardiologie nord") == "cardiologie nord"


@pytest.mark.parametrize("brut, attendu", [
    ("+33 (0)1 99 00 12 34", "0199001234"), ("0033 1 99 00 12 34", "0199001234"), ("01.99.00.12.34 / 01 99 00 56 78", "0199001234"),
    ("poste 12", None), (None, None)])
def test_nettoyer_telephone(brut, attendu):
    assert nettoyer_telephone(brut) == attendu


def test_jaro_winkler_est_sur_100():
    """L'exemple de la documentation d'Oracle, puis les paires qui ont motivé la correction."""
    assert jaro_winkler("shackleford", "shackelford") == 98
    assert jaro_winkler("radiologie", "cardiologie") == 94
    assert jaro_winkler("urgences", "urgences") == 100
    assert jaro_winkler(None, "urgences") == 0


def test_le_script_oracle_attend_les_memes_reponses_que_python():
    """Les cas de 99_verification_oracle.sql, rejoués avec les fonctions Python."""
    fonctions = {f.__name__: f for f in (nettoyer_libelle, racine_libelle, nettoyer_telephone)} | {"score_similarite": jaro_winkler}
    script = (RACINE / "sql" / "99_verification_oracle.sql").read_text(encoding="utf-8")
    valeur = lambda t: None if t == "NULL" else t[1:-1].replace("''", "'")
    cas = re.findall(r"verifier\('([^']+)', (?:TO_CHAR\()?pkg_texte\.(\w+)\((.*?)\)\)?, ('[^']*'|NULL)\);", script)
    assert len(cas) == 17
    for nom, fonction, arguments, attendu in cas:
        obtenu = fonctions[fonction](*[valeur(a) for a in re.findall(r"'(?:[^']|'')*'|NULL", arguments)])
        assert (str(obtenu) if obtenu is not None else None) == valeur(attendu), nom


def test_la_table_des_accents_plsql_est_alignee():
    script = (RACINE / "sql" / "02_fonctions.sql").read_text(encoding="utf-8")
    accents, lettres = (re.search(rf"{c} CONSTANT .*? := '([^']+)'", script)[1] for c in ("c_accents", "c_lettres"))
    assert len(accents) == len(lettres)
    assert [nettoyer_libelle(a) for a in accents] == list(lettres)
