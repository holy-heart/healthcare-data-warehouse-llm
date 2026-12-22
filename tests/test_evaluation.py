import evaluer_rapprochement as ev
import plus_proche
from conftest import RACINE


def test_cinquante_specialites_de_reference():
    assert len(plus_proche.references()) == 50


def test_sans_seuil_tout_est_rapproche():
    refs = plus_proche.references()
    assert plus_proche.rapprocher("Radiologie", 0, refs)[:2] == ("Cardiologie", 94)
    assert plus_proche.rapprocher("Pavillon Lavande", 0, refs)[0] is not None
    assert plus_proche.rapprocher("Pavillon Lavande", 80, refs)[0] is None


def test_mesures_sur_un_cas_calcule_a_la_main():
    annotations = [("a", {"X"}, True), ("b", {"X"}, True), ("c", {"Y"}, True), ("d", set(), False), ("e", {"Z"}, False)]
    m, faux = ev.mesurer({"a": "X", "b": "Y", "c": None, "d": "X", "e": None}, annotations)
    assert m == {"rapproches": 3, "faux": 2, "precision": 0.3333, "rappel": 0.3333}
    assert faux == [("b", "Y"), ("d", "X")]


def test_methode_retenue_sur_la_demonstration():
    annotations = ev.lire_annotations(RACINE / "donnees" / "demo" / "libelles_annotes.csv")
    resultat, fautes = ev.evaluer(annotations)
    assert fautes["Méthode retenue"] == []
    assert resultat["methodes"]["Méthode retenue"]["rappel"] > resultat["methodes"]["Nom le plus proche, seuil 80"]["rappel"]


def test_les_noms_presque_identiques():
    attendus = {"Radiologie": "Imagerie médicale", "Neurochirurgie": "Neurochirurgie", "Radiothérapie": "Radiothérapie", "Diabétologie": "Endocrinologie"}
    noms = {l["code"]: l["nom"] for l in ev.lire_csv(ev.REFERENTIEL / "specialites.csv")}
    r = ev.methode_retenue([*attendus, "Thanatologie", "Unité Bellevue"])
    assert {l: noms[r[l][0]] for l in attendus} == attendus
    assert r["Thanatologie"][:2] == (None, "A_VERIFIER") and r["Unité Bellevue"][:2] == (None, "INCONNU")
