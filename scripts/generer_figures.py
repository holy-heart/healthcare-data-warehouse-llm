"""Schémas et graphique du README. Demande matplotlib.

Les modèles de données sont dessinés à partir des CREATE TABLE de `sql/` : le schéma montre ce que les scripts créent.
"""
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager, pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402
import sqlglot  # noqa: E402
from sqlglot import exp  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
from entrepot_hospitalier.base import SQL, instructions  # noqa: E402

IMAGES = RACINE / "docs" / "images"
for f in (RACINE / "app" / "static").glob("atkinson*.ttf"):
    font_manager.fontManager.addfont(f)
plt.rcParams.update({"font.family": "Atkinson Hyperlegible", "font.size": 12, "text.color": "#17302B"})
ENCRE, TEXTE, VERT, PALE, GRIS, TRAIT, ROUGE = "#17302B", "#45605A", "#0F6B57", "#DCEBE6", "#E9ECEB", "#8FA39D", "#B3261E"


def toile(largeur, hauteur):
    fig = plt.figure(figsize=(largeur, hauteur))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, largeur), ylim=(0, hauteur))
    ax.axis("off")
    return fig, ax


def enregistrer(fig, nom):
    IMAGES.mkdir(parents=True, exist_ok=True)
    fig.savefig(IMAGES / nom, dpi=160, facecolor="white")
    plt.close(fig)


# ------------------------------------------------------------------------------------------------ architecture
STYLE = dict(facecolor=PALE, edgecolor=VERT, linewidth=1.4)


def boite(ax, x, y, titre, detail, l=1.78, h=1.3):
    ax.add_patch(FancyBboxPatch((x, y), l, h, boxstyle="square,pad=0", **STYLE))
    ax.text(x + .13, y + h - .17, titre, weight="bold", va="top", fontsize=12.5, linespacing=1.12)
    ax.text(x + .13, y + .13, detail, va="bottom", fontsize=11, color=TEXTE, linespacing=1.2)


def fleche(ax, a, b, **k):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=11, linewidth=1.3, color=ENCRE, shrinkA=0, shrinkB=0, **k))


def architecture():
    fig, ax = toile(13, 3.15)
    pas, y = 2.1, 1.6
    etapes = [("Documents", "fiches, tableaux,\nrapports"), ("Extraction\npar LLM", "JSON et citation"), ("Contrôle\nde preuve", "citation cherchée\ndans le texte"),
              ("Base Oracle", "zéros, négatifs,\ndoublons"), ("Spécialité\nretrouvée", "règles, puis\nJaro-Winkler"), ("Entrepôt\nen étoile", "analyses SQL")]
    for i, e in enumerate(etapes):
        x = .35 + i * pas
        boite(ax, x, y, *e)
        if i:
            fleche(ax, (x - pas + 1.78 + .04, y + .65), (x - .04, y + .65))
    x0, x1 = .35 + 2 * pas, .35 + 3 * pas + 1.78
    ax.add_patch(Rectangle((x0, .3), x1 - x0, .62, facecolor="white", edgecolor=VERT, linewidth=1.4))
    ax.text((x0 + x1) / 2, .6, "Journal des valeurs écartées, avec la raison", ha="center", va="center", fontsize=12)
    for i in (2, 3):
        x = .35 + i * pas + .89
        fleche(ax, (x, y - .04), (x, .96))
    enregistrer(fig, "architecture.png")


# ------------------------------------------------------------------------------------------------ modèles de données
def tables():
    """{table: ([(colonne, est_cle_primaire, est_cle_etrangere)], [(colonnes, table visée)])}"""
    sortie = {}
    for fichier in ("01_tables.sql", "06_entrepot.sql"):
        for i in instructions((SQL / fichier).read_text(encoding="utf-8")):
            a = sqlglot.parse_one(i, read="oracle")
            if not (isinstance(a, exp.Create) and a.args["kind"] == "TABLE"):
                continue
            primaires = {c.name for c in a.find_all(exp.ColumnDef) if c.find(exp.PrimaryKeyColumnConstraint)}
            primaires |= {x.name for p in a.find_all(exp.PrimaryKey) for x in p.expressions}
            liens = [([c.name for c in f.expressions], f.args["reference"].find(exp.Table).name) for f in a.find_all(exp.ForeignKey)]
            etrangeres = {c for cs, _ in liens for c in cs}
            sortie[a.this.this.name] = ([(c.name, c.name in primaires, c.name in etrangeres) for c in a.this.expressions if isinstance(c, exp.ColumnDef)], liens)
    return sortie


LIGNE, TETE = .27, .4


def dessiner_table(ax, nom, colonnes, x, y, l, accent=False):
    """(x, y) : coin en haut à gauche."""
    h = TETE + LIGNE * len(colonnes) + .1
    ax.add_patch(Rectangle((x, y - h), l, h, facecolor="white", edgecolor=VERT if accent else TRAIT, linewidth=1.6 if accent else 1.1, zorder=2))
    ax.add_patch(Rectangle((x, y - TETE), l, TETE, facecolor=VERT if accent else GRIS, edgecolor="none", zorder=3))
    ax.text(x + .12, y - TETE / 2 - .01, nom, weight="bold", va="center", color="white" if accent else ENCRE, fontsize=12, zorder=4)
    for i, (c, pk, fk) in enumerate(colonnes):
        yy = y - TETE - LIGNE * (i + .5) - .05
        ax.text(x + .12, yy, c, va="center", fontsize=11, weight="bold" if pk else "normal", zorder=4)
        if pk or fk:
            ax.text(x + l - .1, yy, "PK, FK" if pk and fk else "PK" if pk else "FK", va="center", ha="right", fontsize=9.5, color=TEXTE, zorder=4)
    return x, y - h, l, h


def trait(ax, points, pointille=False):
    ax.plot(*zip(*points), color=TRAIT, linewidth=1.4, linestyle=(0, (4, 3)) if pointille else "-", zorder=1, solid_capstyle="butt")


def etoile():
    t = tables()
    fig, ax = toile(13, 6.6)
    l = 3.1
    faits = dessiner_table(ax, "fait_capacite", t["fait_capacite"][0], 4.95, 4.55, l, accent=True)
    places = {"dim_hopital": (.4, 6.2), "dim_geographie": (.4, 3.0), "dim_service": (9.5, 6.2), "dim_source": (9.5, 2.75), "dim_date": (4.95, 1.72)}
    assert {v for _, v in t["fait_capacite"][1]} == set(places)
    rang = {c: i for i, (c, _, _) in enumerate(t["fait_capacite"][0])}
    cle = {v: cs[0] for cs, v in t["fait_capacite"][1]}
    for nom, (x, y) in places.items():
        dessiner_table(ax, nom, t[nom][0], x, y, l if nom != "dim_date" else l)
        yf = 4.55 - TETE - LIGNE * (rang[cle[nom]] + .5) - .05
        yd = y - TETE - LIGNE * .5 - .05
        if nom == "dim_date":
            trait(ax, [(6.5, faits[1]), (6.5, y)])
        elif x < 4:
            trait(ax, [(x + l, yd), (4.2, yd), (4.2, yf), (4.95, yf)])
        else:
            trait(ax, [(x, yd), (8.75, yd), (8.75, yf), (4.95 + l, yf)])
    ax.text(6.5, 6.02, "Une ligne = un service physique,\nvu dans un document daté", ha="center", va="top", fontsize=13, weight="bold", linespacing=1.3)
    ax.text(6.5, 5.32, "Lits déclarés, vides si le document\nne les donne pas", ha="center", va="top", fontsize=11.5, color=TEXTE, linespacing=1.3)
    enregistrer(fig, "modele_etoile.png")


def relationnel():
    t = tables()
    fig, ax = toile(13, 8.3)
    l = 2.75
    X = (.35, 3.6, 6.85, 10.1)
    places = {"depot_document": (X[0], 7.75), "depot_etablissement": (X[0], 5.35), "depot_service": (X[0], 2.05),
              "releve_capacite": (X[1], 7.75), "service": (X[1], 5.65), "hopital": (X[1], 3.3),
              "correspondance": (X[2], 5.2), "commune": (X[2], 1.75),
              "specialite": (X[3], 7.75), "alias_specialite": (X[3], 5.65), "decision_manuelle": (X[3], 3.75)}
    p = {n: dessiner_table(ax, n, t[n][0], x, y, l, accent=n in ("service", "hopital", "releve_capacite")) for n, (x, y) in places.items()}
    milieu = lambda n, i: places[n][1] - TETE - LIGNE * (i + .5) - .05
    col = lambda n, c: next(i for i, k in enumerate(t[n][0]) if k[0] == c)
    droite, gauche = lambda n: places[n][0] + l, lambda n: places[n][0]
    # dépôt : rattachement au document par la gauche
    for n in ("depot_etablissement", "depot_service"):
        trait(ax, [(X[0], milieu(n, 0)), (X[0] - .16, milieu(n, 0)), (X[0] - .16, milieu("depot_document", 0)), (X[0], milieu("depot_document", 0))])
    a = milieu("releve_capacite", col("releve_capacite", "id_document"))
    trait(ax, [(gauche("releve_capacite"), a), (X[0] + l + .25, a), (X[0] + l + .25, milieu("depot_document", 0)), (X[0] + l, milieu("depot_document", 0))])
    trait(ax, [(X[1] + l / 2, p["releve_capacite"][1]), (X[1] + l / 2, places["service"][1])])
    trait(ax, [(X[1] + l / 2, p["service"][1]), (X[1] + l / 2, places["hopital"][1])])
    a, b = milieu("hopital", col("hopital", "code_postal")), milieu("commune", 0)
    trait(ax, [(droite("hopital"), a), (X[2] - .25, a), (X[2] - .25, b), (X[2], b)])
    a, b = milieu("service", col("service", "libelle_nettoye")), milieu("correspondance", 0)
    trait(ax, [(droite("service"), a), (X[2] - .25, a), (X[2] - .25, b), (X[2], b)], pointille=True)
    b = milieu("specialite", 0)
    for n, dx in (("correspondance", 0), ("alias_specialite", 0), ("decision_manuelle", 0)):
        a = milieu(n, col(n, "code_specialite"))
        debut = droite(n) if n == "correspondance" else gauche(n)
        trait(ax, [(debut, a), (X[3] - .25, a), (X[3] - .25, b), (X[3], b)])
    for x, titre in ((X[0], "Dépôt, sans correction"), (X[1], "Base opérationnelle"), (X[2], "Rapprochement tracé"), (X[3], "Référentiel")):
        ax.text(x, 7.98, titre, fontsize=13, weight="bold")
    ax.text(X[2], 7.6, "Le service garde son nom d'origine.\nLa spécialité trouvée est rangée à\npart, avec la méthode et le score.\n\nEn pointillé : lien par le nom\nnettoyé, sans clé étrangère.",
            va="top", fontsize=11.5, color=TEXTE, linespacing=1.35)
    enregistrer(fig, "modele_relationnel.png")


# ------------------------------------------------------------------------------------------------ rapprochement
def rapprochement():
    m = json.loads((RACINE / "resultats" / "mesures_noms_reels.json").read_text(encoding="utf-8"))["rapprochement"]
    total = m["libelles"]
    fig, ax = toile(12, 4.3)
    x0, echelle = 3.35, 8.2 / total
    ax.text(.35, 3.95, f"Que deviennent les {total} vrais noms de services ?", fontsize=15.5, weight="bold", va="center")
    for i, (nom, cle) in enumerate((("Nom le plus proche", "Nom le plus proche, sans seuil"), ("Avec un seuil de 80", "Nom le plus proche, seuil 80"), ("Règles, puis similarité", "Méthode retenue"))):
        v = m["methodes"][cle]
        justes, faux = v["rapproches"] - v["faux"], v["faux"]
        y, x = 2.55 - i * .92, x0
        ax.text(x0 - .2, y + .27, nom, ha="right", va="center", fontsize=13)
        for n, couleur, encre in ((justes, VERT, "white"), (faux, ROUGE, "white"), (total - justes - faux, "#D5DCDA", ENCRE)):
            if n:
                ax.add_patch(Rectangle((x, y), max(n * echelle - .03, .035), .54, facecolor=couleur, linewidth=0))
                if n > 15:
                    ax.text(x + n * echelle / 2, y + .26, str(n), ha="center", va="center", color=encre, fontsize=14, weight="bold")
                else:
                    ax.annotate(f"{n} erreur", (x + .02, y + .56), (x + .02, y + .72), ha="center", va="center", fontsize=11.5, color=ROUGE, weight="bold")
            x += n * echelle
    x = x0
    for couleur, nom in ((VERT, "bonne spécialité"), (ROUGE, "mauvaise spécialité"), ("#D5DCDA", "laissé sans réponse")):
        ax.add_patch(Rectangle((x, 3.38), .2, .2, facecolor=couleur, linewidth=0))
        ax.text(x + .3, 3.475, nom, va="center", fontsize=12)
        x += 2.55
    sans = total - m["identifiables"]
    ax.text(x0, .3, f"{sans} noms sur {total} ne suffisent pas pour trancher : un nom de bâtiment, un service administratif.",
            fontsize=11.5, color=TEXTE, va="center")
    enregistrer(fig, "rapprochement.png")


if __name__ == "__main__":
    architecture()
    relationnel()
    etoile()
    rapprochement()
    print("Figures écrites dans docs/images")
