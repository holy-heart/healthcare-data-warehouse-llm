"""Réunit tout le projet dans un seul fichier, à exécuter dans une vraie base Oracle.

    python scripts/preparer_verification_oracle.py      écrit oracle_complet.sql

Le fichier se colle dans FreeSQL (freesql.com, un Oracle gratuit dans le navigateur) ou se lance avec SQL*Plus ou
SQL Developer. Il crée les tables et les fonctions, insère le jeu de démonstration, exécute les scripts, puis compare
le résultat à celui de la démonstration locale. Dernière ligne attendue : « IDENTIQUE ».
"""
from datetime import datetime
from pathlib import Path
import sys

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
from entrepot_hospitalier.base import SQL, BaseLocale  # noqa: E402
from entrepot_hospitalier.pipeline import DEMO, charger_referentiel, deposer, executer, extraire, lire_csv  # noqa: E402

MESURES = {
    "services": "SELECT COUNT(*) FROM service", "relevés": "SELECT COUNT(*) FROM fait_capacite",
    "lits actuels": "SELECT SUM(lits_declares) FROM v_capacite_actuelle", "anomalies": "SELECT COUNT(*) FROM anomalie",
    "noms rapprochés": "SELECT COUNT(code_specialite) FROM correspondance",
    "somme des scores": "SELECT SUM(score) FROM correspondance", "contrôles en échec": "SELECT COUNT(*) FROM controle WHERE violations > 0"}


def valeur(v):
    if v is None:
        return "NULL"
    if isinstance(v, datetime):
        return f"DATE '{v:%Y-%m-%d}'"
    return str(v) if isinstance(v, int) else "'" + str(v).replace("'", "''") + "'"


class Ecriture:
    """Reçoit les mêmes insertions que la base et les écrit en SQL."""
    def __init__(self):
        self.lignes = []

    def inserer(self, table, colonnes, lignes):
        self.lignes += [f"INSERT INTO {table} ({', '.join(colonnes)}) VALUES ({', '.join(map(valeur, l))});" for l in lignes]


def composer():
    lire = lambda nom: (SQL / nom).read_text(encoding="utf-8")
    locale = BaseLocale()
    executer(locale)
    attendus = {nom: locale.lire(q)[1][0][0] for nom, q in MESURES.items()}
    donnees = Ecriture()
    charger_referentiel(donnees)
    deposer(donnees, extraire(lire_csv(DEMO / "documents.csv"), DEMO, "demo"))
    comparaisons = "\nUNION ALL\n".join(f"SELECT '{nom}' AS mesure, ({q}) AS oracle, {attendus[nom]} AS demonstration FROM dual" for nom, q in MESURES.items())
    fin = (f"CREATE VIEW v_verification AS\n{comparaisons};\n\nSELECT * FROM v_verification;\n\n"
           "SELECT CASE WHEN COUNT(*) = 0 THEN 'IDENTIQUE' ELSE 'DIFFÉRENCE SUR ' || COUNT(*) || ' MESURE(S)' END AS resultat\n"
           "FROM v_verification WHERE oracle <> demonstration OR oracle IS NULL;\n")
    parties = ["SET DEFINE OFF\nSET SERVEROUTPUT ON", lire("01_tables.sql"), lire("02_fonctions.sql"), lire("03_declencheurs.sql"),
               "SELECT name, line, text FROM user_errors;", lire("99_verification_oracle.sql"), lire("06_entrepot.sql"), "\n".join(donnees.lignes)]
    parties += [lire(n) for n in ("04_alimentation.sql", "05_rapprochement.sql", "07_chargement_entrepot.sql", "08_controles.sql")]
    return "\n\n".join(p.strip() for p in parties + ["COMMIT;", fin]) + "\n"


if __name__ == "__main__":
    sortie = RACINE / "oracle_complet.sql"
    sortie.write_text(composer(), encoding="utf-8")
    print(f"Écrit : {sortie.name}")
