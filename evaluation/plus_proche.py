"""La méthode la plus simple, qui sert de point de comparaison : choisir le nom de référence le plus ressemblant.

Le libellé est mis en forme, les suffixes de site et les préfixes sont enlevés, puis on garde la spécialité de référence qui a le
meilleur score de Jaro-Winkler, si ce score atteint le seuil. Les 50 spécialités sont dans `evaluation/references.txt`.
"""
from pathlib import Path
import re
import sys

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
from entrepot_hospitalier.texte import jaro_winkler  # noqa: E402

REFERENCES = RACINE / "evaluation" / "references.txt"
SUFFIXES = (r"\s+(Saint-André|St-André|Andre|SA|Pell|Pellegrin|Sud|Purpan|Rangueil|Larrey|Bordeaux|Toulouse|Strasbourg|"
            r"\s+I|II|III|IV|V|VI|[0-9]+)$")
PREFIXES = r"^(Service|Département|Laboratoire|Pôle|Unité|Centre|Plateforme) (De |D'|du |des |de |d'|)"


def references():
    return REFERENCES.read_text(encoding="utf-8").split("\n")[:-1]


def initcap(t):
    return re.sub(r"[^\W_]+", lambda m: m[0][0].upper() + m[0][1:].lower(), t)


def rapprocher(libelle, seuil, refs):
    """(spécialité de référence ou None, meilleur score, meilleure référence)."""
    t = re.sub(SUFFIXES, "", initcap(libelle.strip()), flags=re.I)
    t = re.sub(PREFIXES, "", t, count=1, flags=re.I).strip().lower()
    score, meilleure = 0, None
    for r in refs:
        s = jaro_winkler(t, r.lower())
        if s > score:
            score, meilleure = s, r
    return (meilleure if score >= seuil else None), score, meilleure
