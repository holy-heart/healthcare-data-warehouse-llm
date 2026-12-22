"""Crée le jeu de démonstration : des documents fictifs et des exemples d'extraction.

    python scripts/generer_demo.py

Tout est inventé : villes, établissements, numéros (plage réservée à la fiction par l'Arcep), adresses en example.org.
Les fichiers `extractions/*.json` sont des EXEMPLES écrits par ce script, pas des réponses de modèle de langage. Des erreurs
typiques d'un LLM y sont ajoutées exprès ; `erreurs_introduites.csv` en garde la liste, pour vérifier qu'on les retrouve.
"""
import csv
import json
from pathlib import Path
import random
import shutil

GRAINE = 2025
DEMO = Path(__file__).resolve().parent.parent / "donnees" / "demo"

VILLES = {"Valmont": ("00110", "Hautes-Rives"), "Rivecourt": ("00240", "Hautes-Rives"), "Port-Élia": ("00310", "Côte-Claire"),
          "Montclair-sur-Ande": ("00420", "Val-d'Ande"), "Saint-Aubrac": ("00530", "Val-d'Ande")}
HOPITAUX = [("Centre hospitalier de Valmont", "CH", "Valmont"), ("Clinique des Tilleuls", "Clinique", "Valmont"),
            ("Hôpital Jean-Fictif", "CHU", "Rivecourt"), ("Hôpital Nord de Rivecourt", "CHU", "Rivecourt"),
            ("Polyclinique de l'Écluse", "Clinique", "Rivecourt"), ("Centre hospitalier de Port-Élia", "CH", "Port-Élia"),
            ("Institut du Phare", "Centre spécialisé", "Port-Élia"), ("Hôpital de la Falaise", "CH", "Port-Élia"),
            ("Centre hospitalier de Montclair", "CH", "Montclair-sur-Ande"), ("Clinique du Vieux-Pont", "Clinique", "Montclair-sur-Ande"),
            ("Hôpital Saint-Aubrac", "CH", "Saint-Aubrac"), ("Maison de santé des Ormes", "Centre spécialisé", "Saint-Aubrac")]

# code de la spécialité attendue -> façons de l'écrire. « None » : aucune spécialité ne peut être déduite du nom.
LIBELLES = {
    "CAR": ["Cardiologie", "Service de Cardiologie", "CARDIOLOGIE", "Cardiolgie", "Cardiologie - hypertension artérielle"],
    "IMA": ["Radiologie", "Imagerie médicale", "Service de radiologie A", "Radiologie et imagerie médicale", "Imagerie 1"],
    "NEU": ["Neurologie", "Unité de Neurologie", "Département de neurologie", "Neurologie adultes"],
    "NCH": ["Neurochirurgie", "Service de neurochirurgie"],
    "PED": ["Pédiatrie", "PEDIATRIE", "Service de pédiatrie 1", "Pédiatrie générale"],
    "URG": ["Urgences", "Service des urgences", "Urgences adultes", "Service d'accueil des urgences"],
    "CHG": ["Chirurgie générale", "Service de chirurgie générale", "Chirurgie"],
    "CAM": ["Chirurgie ambulatoire", "Unité de chirurgie ambulatoire"],
    "ORT": ["Orthopédie", "Chirurgie orthopédique et traumatologique", "Orthopedie"],
    "MIN": ["Médecine interne", "Médecine Interne", "Service de médecine interne et nutrition"],
    "MVA": ["Médecine vasculaire"],
    "PNE": ["Pneumologie", "Service de pneumologie", "Pneumologie - allergologie", "Pneumolgie"],
    "PSY": ["Psychiatrie", "Service de psychatrie 2", "Psychiatrie générale", "Unité de santé mentale"],
    "GER": ["Gériatrie", "Gériatrie aiguë", "Gérontologie 1", "Médecine gériatrique"],
    "GYN": ["Gynécologie-obstétrique", "Maternité", "Gynécologie - Obstétrique"],
    "ONC": ["Oncologie", "Oncologie médicale", "Service d'oncologie"],
    "REA": ["Réanimation", "Médecine intensive - réanimation", "Réanimation polyvalente"],
    "NEP": ["Néphrologie", "Service de néphrologie et d'hémodialyse"],
    "DER": ["Dermatologie", "Dermatolgie"],
    "HEM": ["Hématologie", "Hématologie clinique"],
    "RHU": ["Rhumatologie"],
    "MPR": ["Médecine physique et de réadaptation", "Rééducation"],
    "PAL": ["Soins palliatifs", "Unité de soins palliatifs"],
    None: ["Unité Bellevue", "Pavillon Lavande", "Hôpital de jour", "Le Belvédère", "Thanatologie"],
}
SITES = ["Nord", "Sud"]


def texte_fiche(h, services, annee):
    lignes = [f"FICHE ÉTABLISSEMENT {annee}", "", f"Nom : {h['nom']}", f"Catégorie : {h['categorie']}",
              f"Adresse : {h['adresse']}", f"Commune : {h['code_postal']} {h['ville']}", f"Téléphone : {h['telephone']}", f"Courriel : {h['email']}"]
    if h["capacite_totale"]:
        lignes.append(f"Capacité totale : {h['capacite_totale']} lits")
    lignes += ["", "Services :"]
    lignes += [f"- {s['libelle']}" + (f" ({s['lits']} lits)" if s["lits"] else "") for s in services]
    return lignes


def texte_tableau(h, services, annee):
    large = max(len(s["libelle"]) for s in services) + 2
    lignes = [f"{h['nom'].upper()}", f"{h['adresse']}, {h['code_postal']} {h['ville']}", f"Tél. {h['telephone']}", "",
              f"Capacités au 31 décembre {annee}", "", f"{'SERVICE':<{large}}| LITS"]
    lignes += [f"{s['libelle']:<{large}}| {s['lits'] or 'n.c.'}" for s in services]
    if h["capacite_totale"]:
        lignes.append(f"{'TOTAL':<{large}}| {h['capacite_totale']}")
    return lignes


def texte_rapport(h, services, annee):
    phrases = [f"{h['nom']} est un établissement de type {h['categorie']} situé à {h['ville']} ({h['code_postal']})."]
    if h["capacite_totale"]:
        phrases.append(f"En {annee}, il dispose de {h['capacite_totale']} lits.")
    for s in services:
        phrases.append(f"Le service « {s['libelle']} » compte {s['lits']} lits." if s["lits"]
                       else f"Le service « {s['libelle']} » reçoit des patients sur rendez-vous.")
    phrases.append(f"Contact : {h['adresse']}, téléphone {h['telephone']}, courriel {h['email']}.")
    return [f"Rapport d'activité {annee}", ""] + phrases


def citation(lignes, *mots):
    """Ligne du document qui contient ces mots, la plus courte : « Chirurgie » ne doit pas citer « Chirurgie ambulatoire »."""
    return min((l for l in lignes if all(m in l for m in mots)), key=len)


def main():
    rnd = random.Random(GRAINE)
    for d in ("documents", "extractions"):
        shutil.rmtree(DEMO / d, ignore_errors=True)
        (DEMO / d).mkdir(parents=True)
    formats, erreurs, annotations, documents = [texte_fiche, texte_tableau, texte_rapport], [], {}, []

    for i, (nom, categorie, ville) in enumerate(HOPITAUX):
        cp, region = VILLES[ville]
        h = {"nom": nom, "categorie": categorie, "adresse": f"{rnd.randint(1, 90)} avenue des Exemples", "code_postal": cp, "ville": ville,
             "region": region, "telephone": f"01 99 00 {rnd.randint(10, 99)} {rnd.randint(10, 99)}", "email": f"contact{i + 1:02d}@example.org"}
        codes = rnd.sample([c for c in LIBELLES if c], rnd.randint(7, 11)) + ([None] if i % 2 else [])
        services = []
        for code in codes:
            libelle = rnd.choice(LIBELLES[code])
            services.append({"code": code, "libelle": libelle, "lits": None if rnd.random() < .18 or code is None else rnd.randint(6, 60)})
        if i in (2, 5, 8):          # deux services physiques distincts, une seule spécialité
            for site in SITES:
                services.append({"code": "CAR", "libelle": f"Cardiologie {site}", "lits": rnd.randint(12, 40)})
            services = [s for s in services if s["code"] != "CAR" or s["libelle"].endswith(("Nord", "Sud"))]
        for n, annee in enumerate((2024, 2025)):
            if annee == 2025 and i in (6, 11):          # établissements vus une seule année
                continue
            if n:
                for s in services:
                    if s["lits"]:
                        s["lits"] = max(4, s["lits"] + rnd.randint(-5, 7))
            total = sum(s["lits"] or 0 for s in services) + rnd.randint(5, 40)
            fiche = {**h, "capacite_totale": total if rnd.random() > .25 else None}
            lignes = formats[(i + n) % 3](fiche, services, annee)
            doc = f"{i + 1:02d}_{annee}"
            (DEMO / "documents" / f"{doc}.txt").write_text("\n".join(lignes) + "\n", encoding="utf-8")
            documents.append({"document": f"{doc}.txt", "date_document": f"{annee}-12-31"})
            tableau = formats[(i + n) % 3] is texte_tableau
            entete = lignes[0] if tableau else citation(lignes, nom)
            sortie = {"document": f"{doc}.txt", "origine": "exemple_de_demonstration", "etablissement": {
                "nom": nom, "categorie": None if tableau else categorie, "adresse": fiche["adresse"], "code_postal": cp, "ville": ville,
                "telephone": h["telephone"], "email": None if tableau else h["email"], "capacite_totale": fiche["capacite_totale"], "citation": entete},
                "services": [{"libelle": s["libelle"], "capacite": s["lits"], "citation": citation(lignes, s["libelle"])} for s in services]}
            for s in services:
                annotations[s["libelle"]] = s["code"] or ""
            documents[-1]["sortie"] = sortie

    # ------------------------------------------------------------------ erreurs ajoutées exprès
    def noter(doc, regle, libelle, detail):
        erreurs.append([doc["document"], regle, libelle, detail])

    def tirer(condition):
        possibles = [(d, s) for d in documents for s in d["sortie"]["services"] if condition(s) and not s.get("touche")]
        d, s = rnd.choice(possibles)
        s["touche"] = True
        return d, s
    for _ in range(6):
        d, s = tirer(lambda s: s["capacite"] is None)
        s["capacite"] = rnd.randint(10, 45)
        noter(d, "CAPACITE_NON_CITEE", s["libelle"], f"{s['capacite']} lits inventés")
    inventes = ["Ophtalmologie", "Urologie", "Stomatologie", "Allergologie"]
    for d, libelle in zip(rnd.sample([d for d in documents if d["document"] != "07_2024.txt"], len(inventes)), inventes):
        lits = rnd.randint(10, 45)
        d["sortie"]["services"].append({"libelle": libelle, "capacite": lits, "touche": True,
                                        "citation": f"Le service {libelle} dispose de {lits} lits."})
        noter(d, "CITATION_ABSENTE", libelle, "service inventé, absent du document")
    for _ in range(5):
        d, s = tirer(lambda s: s["capacite"] is None)
        s["capacite"] = 0
        noter(d, "CAPACITE_ZERO", s["libelle"], "0 à la place d'une valeur absente")
    for _ in range(2):
        d, s = tirer(lambda s: s["capacite"])
        noter(d, "CAPACITE_NEGATIVE", s["libelle"], f"-{s['capacite']} au lieu de {s['capacite']}")
        s["capacite"] = -s["capacite"]
    for _ in range(5):
        d, s = tirer(lambda s: s["capacite"])
        d["sortie"]["services"].append({**s, "libelle": f"  {s['libelle'].upper()} "})
        noter(d, "DOUBLON", s["libelle"], "même service cité deux fois")
    avec_total = [d for d in documents if d["sortie"]["etablissement"]["capacite_totale"]]
    for d in rnd.sample(avec_total, 2):
        libre = next(s for s in d["sortie"]["services"] if s["capacite"] and not s.get("touche"))
        libre["touche"] = True
        libre["capacite"] *= 100
        noter(d, "CAPACITE_NON_CITEE", libre["libelle"], "deux zéros de trop")
    for d in documents:
        for s in d["sortie"]["services"]:
            s.pop("touche", None)
        texte = json.dumps(d["sortie"], ensure_ascii=False, indent=2)
        if d["document"] == "07_2024.txt":
            texte = texte[: len(texte) * 2 // 3]
            noter(d, "JSON_INVALIDE", "", "réponse coupée")
            erreurs[:] = [e for e in erreurs if e[0] != d["document"] or e[1] == "JSON_INVALIDE"]
        (DEMO / "extractions" / d["document"].replace(".txt", ".json")).write_text(texte + "\n", encoding="utf-8")

    def ecrire(nom, entete, lignes):
        with open(DEMO / nom, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(entete)
            w.writerows(lignes)
    ecrire("documents.csv", ["document", "date_document"], [[d["document"], d["date_document"]] for d in documents])
    ecrire("erreurs_introduites.csv", ["document", "regle", "libelle", "detail"], sorted(erreurs))
    ecrire("libelles_annotes.csv", ["libelle", "code_specialite"], sorted(annotations.items()))
    print(f"{len(HOPITAUX)} établissements, {len(documents)} documents, {sum(len(d['sortie']['services']) for d in documents)} lignes de service, "
          f"{len(annotations)} libellés différents, {len(erreurs)} erreurs introduites")


if __name__ == "__main__":
    main()
