"""Fonctions de texte partagées par la démonstration et les tests.

Chacune a son équivalent en PL/SQL dans `sql/02_fonctions.sql`. `sql/99_verification_oracle.sql` compare les deux
sur les mêmes exemples quand on dispose d'une base Oracle.
"""
import re
import unicodedata

_GENERIQUES = r"(service|departement|unite|pole|laboratoire|centre|plateforme|secteur)"


def sans_accent(texte):
    decompose = unicodedata.normalize("NFD", texte.replace("œ", "oe").replace("Œ", "OE"))
    return "".join(c for c in decompose if not unicodedata.combining(c))


def nettoyer_libelle(libelle):
    """Forme comparable d'un nom de service : « Service de Cardiologie  Sud » -> « cardiologie sud ».

    Le site ou le numéro (« Sud », « II ») est gardé : deux services physiques différents ne doivent pas se confondre.
    """
    if libelle is None:
        return None
    t = re.sub(r"[^a-z0-9]+", " ", sans_accent(libelle).lower()).strip()
    t = re.sub(rf"^{_GENERIQUES} ((de|du|des|d) )?((la|le|les|l) )?", "", t).strip()
    return t or None


def jaro_winkler(a, b):
    """Similarité de Jaro-Winkler, entier de 0 à 100 comme UTL_MATCH.JARO_WINKLER_SIMILARITY d'Oracle."""
    if not a or not b:
        return 0
    if a == b:
        return 100
    fenetre = max(max(len(a), len(b)) // 2 - 1, 0)
    pris_a, pris_b, communs = [False] * len(a), [False] * len(b), 0
    for i, c in enumerate(a):
        for j in range(max(0, i - fenetre), min(len(b), i + fenetre + 1)):
            if not pris_b[j] and b[j] == c:
                pris_a[i] = pris_b[j] = True
                communs += 1
                break
    if not communs:
        return 0
    sa = [c for c, p in zip(a, pris_a) if p]
    sb = [c for c, p in zip(b, pris_b) if p]
    transpositions = sum(x != y for x, y in zip(sa, sb)) / 2
    jaro = (communs / len(a) + communs / len(b) + (communs - transpositions) / communs) / 3
    prefixe = 0
    for x, y in zip(a[:4], b[:4]):
        if x != y:
            break
        prefixe += 1
    return round(100 * (jaro + prefixe * 0.1 * (1 - jaro)))


def racine_libelle(libelle):
    """Enlève les numéros et lettres de fin : « psychatrie 2 » -> « psychatrie »."""
    return re.sub(r"( ([0-9]+|[a-z]|[ivx]+))+$", "", libelle) if libelle else libelle


def nettoyer_telephone(telephone):
    """Premier numéro cité, dix chiffres, ou rien si ce n'est pas un numéro français."""
    if not telephone:
        return None
    t = re.sub(r"[^0-9+]", "", re.split(r"[;/]", telephone)[0])
    t = re.sub(r"^(\+33|0033)0?", "0", t)
    return t if re.fullmatch(r"0[0-9]{9}", t) else None
