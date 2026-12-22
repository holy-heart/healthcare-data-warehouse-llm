"""La chaîne complète, du dossier de documents aux résultats.

    python -m entrepot_hospitalier.pipeline                         démonstration, sans clé ni base à installer
    python -m entrepot_hospitalier.pipeline --extraction llm        un vrai modèle lit les documents (voir env.example)
    python -m entrepot_hospitalier.pipeline --base oracle           charge une base Oracle (voir env.example)
"""
import argparse
import csv
from datetime import datetime
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import time

from .base import SQL, BaseLocale, BaseOracle
from .extraction import appeler_modele, controler

RACINE = Path(__file__).resolve().parent.parent
REFERENTIEL = RACINE / "donnees" / "referentiel"
DEMO = RACINE / "donnees" / "demo"
RESULTATS = RACINE / "resultats"
journal = logging.getLogger("pipeline")


def lire_csv(chemin):
    with open(chemin, encoding="utf-8", newline="") as f:
        return [{k: (v if v != "" else None) for k, v in ligne.items()} for ligne in csv.DictReader(f)]


def charger_environnement(chemin=RACINE / ".env"):
    if chemin.exists():
        for ligne in chemin.read_text(encoding="utf-8").splitlines():
            if m := re.match(r"\s*([A-Z_]+)\s*=\s*(.*?)\s*$", ligne):
                os.environ.setdefault(m[1], m[2])


def charger_referentiel(base, dossier=DEMO):
    for table, chemin in (("specialite", REFERENTIEL / "specialites.csv"), ("alias_specialite", REFERENTIEL / "alias.csv"),
                          ("parametre", REFERENTIEL / "parametres.csv"), ("commune", dossier / "communes.csv"),
                          ("decision_manuelle", dossier / "decisions.csv")):
        lignes = lire_csv(chemin)
        if table == "parametre":
            lignes = [{**l, "valeur": int(l["valeur"])} for l in lignes]
        if lignes:
            base.inserer(table, list(lignes[0]), [list(l.values()) for l in lignes])


def extraire(documents, dossier, mode):
    """Rend, pour chaque document : sa ligne de dépôt, son extraction contrôlée et ses anomalies."""
    for i, d in enumerate(documents, 1):
        texte = (dossier / "documents" / d["document"]).read_text(encoding="utf-8")
        if mode == "llm":
            brut, origine = appeler_modele(texte), f"modèle {os.environ.get('LLM_MODELE')}"
        else:
            brut, origine = (dossier / "extractions" / d["document"].replace(".txt", ".json")).read_text(encoding="utf-8"), "exemple de démonstration"
        extraction, anomalies = controler(brut, texte)
        depot = [i, d["document"], datetime.strptime(d["date_document"], "%Y-%m-%d"), origine, hashlib.sha256(texte.encode()).hexdigest()]
        yield depot, extraction, [["EXTRACTION", regle, d["document"], libelle, valeur, action] for regle, libelle, valeur, action in anomalies]


def deposer(base, resultats):
    documents, etablissements, services, anomalies = [], [], [], []
    for depot, e, a in resultats:
        documents.append(depot)
        anomalies += a
        if e is None:
            continue
        h = e.etablissement
        etablissements.append([depot[0], h.nom, h.categorie, h.adresse, h.code_postal, h.ville, h.telephone, h.email, h.capacite_totale])
        services += [[depot[0], rang, s.libelle, s.capacite, s.citation] for rang, s in enumerate(e.services, 1)]
    base.inserer("depot_document", ["id_document", "nom_fichier", "date_document", "origine", "empreinte"], documents)
    base.inserer("depot_etablissement", ["id_document", "nom", "categorie", "adresse", "code_postal", "ville", "telephone", "email", "capacite_totale"], etablissements)
    base.inserer("depot_service", ["id_document", "rang", "libelle", "capacite", "citation"], services)
    base.inserer("anomalie", ["etape", "regle", "nom_fichier", "libelle", "valeur", "action"], anomalies)
    return len(documents), len(etablissements), len(services)


def analyses():
    """Les requêtes de 09_analyses.sql : (nom, question, SQL)."""
    texte = (SQL / "09_analyses.sql").read_text(encoding="utf-8")
    return [(m[1], m[2].strip(), m[3].strip()) for m in re.finditer(r"^-- @(\w+) \| (.*)\n([\s\S]*?);", texte, re.M)]


def executer(base, dossier=DEMO, mode="demo"):
    debut = time.perf_counter()
    for script in ("01_tables.sql", "02_fonctions.sql", "03_declencheurs.sql", "06_entrepot.sql"):
        base.executer_script(script)
    try:
        charger_referentiel(base, dossier)
        lus, gardes, lignes = deposer(base, extraire(lire_csv(dossier / "documents.csv"), dossier, mode))
        journal.info("%s documents lus, %s gardés, %s lignes de service déposées", lus, gardes, lignes)
        for script in ("04_alimentation.sql", "05_rapprochement.sql", "07_chargement_entrepot.sql", "08_controles.sql"):
            base.executer_script(script)
        base.valider()
    except Exception:
        base.annuler()          # tout ou rien : jamais d'entrepôt à moitié chargé
        raise
    un = lambda q: base.lire(q)[1][0][0]
    bilan = {
        "base": base.nom, "extraction": mode, "documents_lus": lus, "documents_rejetes": lus - gardes, "lignes_de_service_deposees": lignes,
        "hopitaux": un("SELECT COUNT(*) FROM hopital"), "services": un("SELECT COUNT(*) FROM service"),
        "releves_de_capacite": un("SELECT COUNT(*) FROM fait_capacite"), "capacites_connues": un("SELECT COUNT(lits_declares) FROM fait_capacite"),
        "libelles_differents": un("SELECT COUNT(*) FROM correspondance"),
        "specialites_trouvees": un("SELECT COUNT(DISTINCT code_specialite) FROM correspondance"),
        "correspondances": {f"{m} / {s}": n for m, s, n in base.lire(
            "SELECT methode, statut, COUNT(*) FROM correspondance GROUP BY methode, statut ORDER BY methode, statut")[1]},
        "anomalies": dict(base.lire("SELECT regle, COUNT(*) FROM anomalie GROUP BY regle ORDER BY regle")[1]),
        "controles": dict(base.lire("SELECT nom, violations FROM controle ORDER BY nom")[1]),
        "duree_s": round(time.perf_counter() - debut, 2),
    }
    for regle, n in bilan["anomalies"].items():
        journal.info("  %-22s %s", regle, n)
    ko = [n for n, v in bilan["controles"].items() if v]
    journal.info("%s services dans %s hôpitaux, %s contrôles sur %s sans violation, %.1f s", bilan["services"], bilan["hopitaux"],
                 len(bilan["controles"]) - len(ko), len(bilan["controles"]), bilan["duree_s"])
    for n in ko:
        journal.error("Contrôle en échec : %s (%s)", n, bilan["controles"][n])
    return bilan


def exporter(base, bilan, dossier=RESULTATS):
    dossier.mkdir(exist_ok=True)
    (dossier / "bilan.json").write_text(json.dumps(bilan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    exports = [(nom, sql) for nom, _, sql in analyses()] + [
        ("correspondances", "SELECT s.libelle_origine, c.libelle_nettoye, p.nom AS specialite, c.statut, c.methode, c.score, c.ecart, c.alias_retenu "
                            "FROM (SELECT DISTINCT libelle_origine, libelle_nettoye FROM service) s JOIN correspondance c ON c.libelle_nettoye = s.libelle_nettoye "
                            "LEFT JOIN specialite p ON p.code = c.code_specialite ORDER BY s.libelle_origine"),
        ("anomalies", "SELECT etape, regle, nom_fichier, libelle, valeur, action FROM anomalie ORDER BY nom_fichier, regle, libelle")]
    for nom, sql in exports:
        colonnes, lignes = base.lire(sql)
        with open(dossier / f"{nom}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(colonnes)
            w.writerows(lignes)


def main(arguments=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--extraction", choices=["demo", "llm"], default="demo")
    p.add_argument("--base", choices=["locale", "oracle"], default="locale")
    p.add_argument("--dossier", type=Path, default=DEMO, help="dossier qui contient documents.csv et documents/")
    a = p.parse_args(arguments)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    charger_environnement()
    if a.base == "oracle":
        manquants = [v for v in ("ORACLE_UTILISATEUR", "ORACLE_MOT_DE_PASSE", "ORACLE_DSN") if not os.environ.get(v)]
        if manquants:
            raise SystemExit(f"À renseigner dans .env : {', '.join(manquants)}")
        base = BaseOracle(*(os.environ[v] for v in ("ORACLE_UTILISATEUR", "ORACLE_MOT_DE_PASSE", "ORACLE_DSN")))
    else:
        base = BaseLocale()
    bilan = executer(base, a.dossier, a.extraction)
    # `resultats/` contient la démonstration publiée : un autre essai ne l'écrase pas
    sortie = RESULTATS if (a.extraction, a.base, a.dossier) == ("demo", "locale", DEMO) else RACINE / "resultats_personnels"
    exporter(base, bilan, sortie)
    journal.info("Résultats écrits dans %s", sortie)
    return bilan


if __name__ == "__main__":
    main()
