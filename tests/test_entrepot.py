import csv
import json

import pytest
from conftest import RACINE

from entrepot_hospitalier.base import PLSQL, SQL, BaseLocale, BaseOracle, instructions
from entrepot_hospitalier.pipeline import DEMO, analyses, executer, exporter, lire_csv


def un(base, requete):
    return base.lire(requete)[1][0][0]


def test_toutes_les_erreurs_introduites_sont_retrouvees_et_rien_d_autre(demo):
    trouvees = {(f, r, (l or "").lower()) for f, r, l in demo[0].lire("SELECT nom_fichier, regle, TRIM(libelle) FROM anomalie")[1]}
    attendues = {(e["document"], e["regle"], (e["libelle"] or "").lower()) for e in lire_csv(DEMO / "erreurs_introduites.csv")}
    assert len(attendues) == 25 and trouvees == attendues


def test_les_controles_sont_tous_a_zero(demo):
    assert len(demo[1]["controles"]) == 11 and not any(demo[1]["controles"].values())


def test_les_controles_savent_echouer():
    """Un contrôle qui passe toujours ne prouve rien : on abîme la base et il doit le dire."""
    base = BaseLocale()
    executer(base)
    base.cnx.execute("DELETE FROM fait_capacite WHERE cle_source = 1")
    base.executer_script("08_controles.sql")
    echecs = {n for n, v in base.lire("SELECT nom, violations FROM controle")[1] if v}
    assert echecs == {"Aucun relevé perdu ni ajouté entre la base et l'entrepôt", "Même nombre de lits dans la base et dans l'entrepôt"}


def test_deux_services_physiques_de_meme_specialite_restent_separes(demo):
    _, lignes = demo[0].lire("""SELECT h.nom, COUNT(DISTINCT s.cle_service) AS n FROM dim_service s
        JOIN fait_capacite f ON f.cle_service = s.cle_service JOIN dim_hopital h ON h.cle_hopital = f.cle_hopital
        WHERE s.libelle_origine IN ('Cardiologie Nord', 'Cardiologie Sud') AND s.specialite = 'Cardiologie' GROUP BY h.nom""")
    assert lignes and all(n == 2 for _, n in lignes)


def test_le_meme_nom_de_service_existe_dans_plusieurs_hopitaux(demo):
    assert un(demo[0], "SELECT MAX(n) FROM (SELECT COUNT(DISTINCT id_hopital) AS n FROM service GROUP BY libelle_nettoye) x") > 1


def test_une_capacite_absente_reste_absente(demo):
    assert un(demo[0], "SELECT COUNT(*) FROM fait_capacite WHERE lits_declares <= 0") == 0
    assert un(demo[0], "SELECT COUNT(*) FROM fait_capacite WHERE lits_declares IS NULL") > 0


def test_la_capacite_actuelle_vient_du_document_le_plus_recent(demo):
    base = demo[0]
    attendu = {}
    for service, jour, lits in base.lire("SELECT cle_service, cle_date, lits_declares FROM fait_capacite ORDER BY cle_date")[1]:
        if lits is not None:
            attendu[service] = (jour, lits)
    assert {s: (j, l) for s, j, l in base.lire("SELECT cle_service, cle_date, lits_declares FROM v_capacite_actuelle")[1]} == attendu


def test_relancer_le_chargement_ne_change_rien():
    base = BaseLocale()
    bilan = executer(base)
    avant = {t: base.lire(f"SELECT * FROM {t} ORDER BY 1, 2")[1] for t in ("service", "correspondance", "fait_capacite", "dim_service")}
    for script in ("04_alimentation.sql", "05_rapprochement.sql", "07_chargement_entrepot.sql", "08_controles.sql"):
        base.executer_script(script)
    assert avant == {t: base.lire(f"SELECT * FROM {t} ORDER BY 1, 2")[1] for t in avant}
    assert dict(base.lire("SELECT regle, COUNT(*) FROM anomalie GROUP BY regle ORDER BY regle")[1]) == bilan["anomalies"]


def test_une_decision_humaine_passe_avant_le_calcul():
    base = BaseLocale()
    executer(base)
    base.inserer("decision_manuelle", ["libelle_nettoye", "code_specialite", "motif"], [["thanatologie", None, "aucune spécialité de soins"]])
    base.executer_script("05_rapprochement.sql")
    assert base.lire("SELECT statut, methode, code_specialite FROM correspondance WHERE libelle_nettoye = 'thanatologie'")[1] == [("MANUEL", "DECISION", None)]


def test_la_base_refuse_un_service_sans_hopital(demo):
    import duckdb
    with pytest.raises(duckdb.ConstraintException):
        demo[0].cnx.execute("INSERT INTO service VALUES (9999, 9999, 'Test', 'test')")


def test_les_analyses_repondent(demo):
    requetes = analyses()
    assert len(requetes) == 7 and all(demo[0].lire(sql)[1] for _, _, sql in requetes)


def test_les_resultats_publies_sont_ceux_du_code(demo, tmp_path):
    exporter(*demo, tmp_path)
    for f in tmp_path.iterdir():
        publie = (RACINE / "resultats" / f.name).read_text(encoding="utf-8")
        if f.suffix == ".json":
            a, b = json.loads(f.read_text(encoding="utf-8")), json.loads(publie)
            a.pop("duree_s"), b.pop("duree_s")
            assert a == b
        else:
            assert f.read_text(encoding="utf-8") == publie, f.name


def test_les_scripts_sql_se_lisent_en_dialecte_oracle():
    """Analyse syntaxique par sqlglot. Le PL/SQL (02, 03, 99) n'est pas couvert : seule une base Oracle peut le valider."""
    import sqlglot
    fichiers = [f for f in sorted(SQL.glob("*.sql")) if f.name not in PLSQL | {"99_verification_oracle.sql"}]
    assert len(fichiers) == 7
    for f in fichiers:
        for i in instructions(f.read_text(encoding="utf-8")):
            sqlglot.parse_one(i, read="oracle")


def test_le_plsql_est_decoupe_par_objet():
    assert [len(instructions((SQL / f).read_text(encoding="utf-8"))) for f in sorted(PLSQL)] == [2, 2]


def test_chargement_oracle_sans_base(monkeypatch):
    """Un faux pilote : ordre des scripts, paramètres, validation à la fin et annulation en cas d'erreur. Oracle n'est pas exécuté."""
    import sys
    import types
    ordres, lots, etats = [], {}, []

    class Curseur:
        description = [("N",)]
        __enter__ = lambda self: self
        __exit__ = lambda *_: None
        execute = lambda self, sql, *_: ordres.append(sql)
        executemany = lambda self, sql, lignes: lots.setdefault(sql.split()[2], (sql, lignes))
        fetchone = lambda self: None
        fetchall = lambda self: [(0,)] if "COUNT" in ordres[-1] and "GROUP BY" not in ordres[-1] else []

    cnx = types.SimpleNamespace(cursor=Curseur, commit=lambda: etats.append("commit"), rollback=lambda: etats.append("rollback"))
    monkeypatch.setitem(sys.modules, "oracledb", types.SimpleNamespace(connect=lambda **k: cnx))
    base = BaseOracle("u", "p", "d")
    executer(base)
    assert etats == ["commit"]
    assert sum(o.startswith("CREATE OR REPLACE PACKAGE") or "\nCREATE OR REPLACE PACKAGE" in o for o in ordres) == 2
    sql, lignes = lots["depot_service"]
    assert sql.count(":") == len(lignes[0]) == 5 and not any(l[1] in sql for l in lots["depot_etablissement"][1])
    monkeypatch.setattr(base, "inserer", lambda *a: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        executer(base)
    assert etats == ["commit", "rollback"]


def test_aucune_personne_dans_les_donnees():
    colonnes = {c for f in DEMO.glob("*.csv") for c in next(csv.reader(open(f, encoding="utf-8")))}
    assert not colonnes & {"prenom", "nom_personne", "directeur", "medecin"}
    for f in (DEMO / "documents").iterdir():
        texte = f.read_text(encoding="utf-8")
        assert not any(m in texte for m in ("Dr ", "Pr ", "Directeur", "Directrice"))
