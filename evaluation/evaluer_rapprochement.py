"""Le rapprochement trouve-t-il la bonne spécialité ? Compare plusieurs méthodes sur des libellés annotés.

    python evaluation/evaluer_rapprochement.py                                   libellés de démonstration
    python evaluation/evaluer_rapprochement.py --annotations fichier.csv         vos libellés

Le CSV a deux colonnes : libelle, code_specialite. Plusieurs codes acceptés se séparent par « | » ; vide = aucune spécialité ;
« ? » à la fin = réponse facultative (le nom seul ne suffit pas pour trancher).
La méthode retenue est évaluée en exécutant `sql/05_rapprochement.sql`, pas une copie.
"""
import argparse
import csv
import json
from pathlib import Path
import sys

RACINE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RACINE), str(RACINE / "evaluation")]
import plus_proche  # noqa: E402

from entrepot_hospitalier.base import BaseLocale  # noqa: E402
from entrepot_hospitalier.pipeline import REFERENTIEL, charger_referentiel, lire_csv  # noqa: E402
from entrepot_hospitalier.texte import nettoyer_libelle  # noqa: E402


def lire_annotations(chemin):
    sortie = []
    for l in lire_csv(chemin):
        g = l["code_specialite"] or ""
        sortie.append((l["libelle"], set(filter(None, g.rstrip("?").split("|"))), bool(g) and not g.endswith("?")))
    return sortie


def methode_retenue(libelles, similarite=True):
    """Fait passer les libellés dans le script SQL et rend libellé -> (code ou None, statut, méthode)."""
    base = BaseLocale()
    base.executer_script("01_tables.sql")
    charger_referentiel(base)
    if not similarite:
        base.cnx.execute("UPDATE parametre SET valeur = 999 WHERE nom LIKE 'SEUIL%'")
    base.inserer("hopital", ["id_hopital", "nom_nettoye", "nom", "code_postal"], [[1, "evaluation", "Évaluation", "00110"]])
    cles = {l: nettoyer_libelle(l) for l in libelles}
    uniques = sorted({c for c in cles.values() if c})
    base.inserer("service", ["id_service", "id_hopital", "libelle_origine", "libelle_nettoye"], [[i, 1, c, c] for i, c in enumerate(uniques, 1)])
    base.executer_script("05_rapprochement.sql")
    trouve = {l: (code, statut, m) for l, code, statut, m in base.lire("SELECT libelle_nettoye, code_specialite, statut, methode FROM correspondance")[1]}
    return {l: trouve.get(c, (None, "INCONNU", "SIMILARITE")) for l, c in cles.items()}


def mesurer(reponses, annotations):
    """Précision : part des rapprochements qui sont justes. Rappel : part des libellés identifiables bien classés."""
    faits = [(l, reponses[l], acceptes) for l, acceptes, _ in annotations if reponses[l]]
    faux = [(l, r) for l, r, acceptes in faits if r not in acceptes]
    attendus = [(l, acceptes) for l, acceptes, obligatoire in annotations if obligatoire]
    bons = sum(reponses[l] in acceptes for l, acceptes in attendus)
    return {"rapproches": len(faits), "faux": len(faux), "precision": round(1 - len(faux) / len(faits), 4) if faits else None,
            "rappel": round(bons / len(attendus), 4)}, faux


def evaluer(annotations):
    libelles = [l for l, _, _ in annotations]
    alias = {l["alias"]: l["code_specialite"] for l in lire_csv(REFERENTIEL / "alias.csv")}
    refs = plus_proche.references()
    codes = {r: alias[nettoyer_libelle(r)] for r in refs}
    tableau, fautes = {}, {}
    for nom, seuil in (("Nom le plus proche, sans seuil", 0), ("Nom le plus proche, seuil 80", 80), ("Nom le plus proche, seuil 95", 95)):
        r = {l: codes.get(plus_proche.rapprocher(l, seuil, refs)[0]) for l in libelles}
        tableau[nom], fautes[nom] = mesurer(r, annotations)
    for nom, sim in (("Règles et alias, sans Jaro-Winkler", False), ("Méthode retenue", True)):
        details = methode_retenue(libelles, sim)
        tableau[nom], fautes[nom] = mesurer({l: d[0] for l, d in details.items()}, annotations)
    statuts = {}
    for d in details.values():
        statuts[d[1]] = statuts.get(d[1], 0) + 1
    return {"libelles": len(libelles), "identifiables": sum(o for _, _, o in annotations), "methodes": tableau, "statuts_methode_retenue": statuts}, fautes


def main(arguments=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--annotations", type=Path, default=RACINE / "donnees" / "demo" / "libelles_annotes.csv")
    p.add_argument("--sortie", type=Path, default=RACINE / "resultats" / "rapprochement_demo.json")
    p.add_argument("--erreurs", action="store_true", help="afficher les rapprochements faux")
    a = p.parse_args(arguments)
    resultat, fautes = evaluer(lire_annotations(a.annotations))
    a.sortie.parent.mkdir(exist_ok=True)
    a.sortie.write_text(json.dumps(resultat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{resultat['libelles']} libellés, dont {resultat['identifiables']} identifiables")
    for nom, m in resultat["methodes"].items():
        print(f"  {nom:<36} rapprochés {m['rapproches']:>4}   faux {m['faux']:>4}   précision {m['precision']:.1%}   rappel {m['rappel']:.1%}")
        if a.erreurs:
            for l, r in fautes[nom]:
                print(f"      {l} -> {r}")
    return resultat


if __name__ == "__main__":
    main()
