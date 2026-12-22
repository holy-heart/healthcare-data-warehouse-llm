"""Démonstration. Lancer depuis la racine du dépôt : streamlit run app/application.py"""
from html import escape
import json
import logging
from pathlib import Path
import sys

import altair as alt
import pandas as pd
import streamlit as st

RACINE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RACINE), str(RACINE / "evaluation")]

import plus_proche  # noqa: E402
from evaluer_rapprochement import methode_retenue  # noqa: E402

from entrepot_hospitalier.base import BaseLocale  # noqa: E402
from entrepot_hospitalier.pipeline import DEMO, REFERENTIEL, analyses, executer, lire_csv  # noqa: E402
from entrepot_hospitalier.texte import nettoyer_libelle  # noqa: E402

VERT, ROUGE, OCRE, ENCRE, GRIS = "#0F6B57", "#B3261E", "#8A5A00", "#17302B", "#8FA39D"
MOTIFS = {"CITATION_ABSENTE": "la phrase citée n'est pas dans le document", "CAPACITE_NON_CITEE": "ce nombre n'est pas écrit dans le document",
          "CAPACITE_ZERO": "0 voulait dire « inconnu »", "CAPACITE_NEGATIVE": "nombre négatif", "DOUBLON": "déjà cité plus haut"}
STYLE = f"""<style>
.block-container {{max-width: 1180px; padding-top: 2.4rem;}}
[data-testid="stHeader"] {{background: transparent;}}
.titre h1 {{font-size: 2.05rem; line-height: 1.12; margin: 0 0 .4rem; padding: 0; letter-spacing: -.015em;}}
.titre p {{max-width: 70ch; margin: 0 0 .4rem; color: #45605A;}}
.feuille {{font: 400 .84rem/1.62 "Courier Prime", monospace; background: #FBFCFB; border: 1px solid #C4D3CE; padding: 20px 22px; white-space: pre; overflow-x: auto;}}
.feuille .ok {{box-shadow: inset 0 -.55em #CFE8E0;}}
.feuille .ko {{box-shadow: inset 0 -.55em #F6D3CF;}}
.suivi {{width: 100%; border-collapse: collapse; font-size: .9rem;}}
.suivi th {{text-align: left; font-weight: 700; padding: 0 10px 8px 0; border-bottom: 2px solid {ENCRE};}}
.suivi td {{padding: 7px 10px 7px 0; border-bottom: 1px solid #DDE7E3; vertical-align: top; line-height: 1.35;}}
.suivi .n {{text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; padding-right: 22px;}}
.suivi .n:last-child {{padding-right: 0;}}
.suivi small {{display: block; color: {ROUGE}; font-size: .82rem;}}
.suivi del {{color: {ROUGE};}}
.douteux {{color: {OCRE}; font-weight: 700;}} .rien {{color: #6B807A;}}
.duo {{display: grid; grid-template-columns: 1fr 1fr; gap: 0 34px; margin: .4rem 0 1.4rem;}}
.duo div {{border-top: 2px solid {ENCRE}; padding: 12px 0;}}
.duo b {{display: block; font-size: 1.45rem; line-height: 1.2; margin: 3px 0;}}
.duo span {{color: #45605A; font-size: .92rem;}}
@media (max-width: 760px) {{.duo {{grid-template-columns: 1fr;}}}}
</style>"""

st.set_page_config(page_title="Documents hospitaliers", page_icon=":material/assignment:", layout="wide")


@st.cache_resource(show_spinner="Chargement des documents dans l'entrepôt…")
def charger():
    logging.disable(logging.INFO)
    base = BaseLocale()
    return base, executer(base)


@st.cache_data
def table(sql):
    colonnes, lignes = charger()[0].lire(sql)
    return pd.DataFrame(lignes, columns=colonnes)


@st.cache_data
def referentiel():
    alias = {l["alias"]: l["code_specialite"] for l in lire_csv(REFERENTIEL / "alias.csv")}
    noms = {l["code"]: l["nom"] for l in lire_csv(REFERENTIEL / "specialites.csv")}
    return alias, noms


base, bilan = charger()
st.html(STYLE)
st.html("""<div class="titre"><h1>Combien de lits, dans quel service, et qui le dit ?</h1>
<p>Chaque hôpital présente ses services à sa façon. Cette démonstration suit l'information depuis le document jusqu'à l'entrepôt de
données. Les établissements sont fictifs, et les extractions sont des exemples écrits à l'avance : aucun modèle n'est appelé ici.</p></div>""")
suivre, rapprocher, analyser = st.tabs(["Suivre un document", "Reconnaître un service", "Interroger l'entrepôt"])

# ------------------------------------------------------------------------------------------------ un document, ligne par ligne
with suivre:
    documents = table("SELECT nom_fichier FROM depot_document ORDER BY nom_fichier").nom_fichier.tolist()
    noms = {}
    for d in documents:
        premier = (DEMO / "documents" / d).read_text(encoding="utf-8")
        noms[d] = next((n for n in table("SELECT nom FROM hopital").nom if n.lower() in premier.lower()), "Institut du Phare")
    choix = st.selectbox("Document", documents, index=documents.index("03_2025.txt"), format_func=lambda d: f"{noms[d]}, {d[3:7]}")
    texte = (DEMO / "documents" / choix).read_text(encoding="utf-8")
    anomalies = table("SELECT regle, nom_fichier, libelle, valeur FROM anomalie")
    anomalies = anomalies[anomalies.nom_fichier == choix]
    faits = table("""SELECT s.nom_fichier, d.libelle_origine, d.specialite, d.statut, f.lits_declares
                     FROM fait_capacite f JOIN dim_source s ON s.cle_source = f.cle_source JOIN dim_service d ON d.cle_service = f.cle_service""")
    faits = {nettoyer_libelle(r.libelle_origine): r for r in faits[faits.nom_fichier == choix].itertuples()}
    gauche, droite = st.columns([5, 7], gap="large")
    try:
        services = json.loads((DEMO / "extractions" / choix.replace(".txt", ".json")).read_text(encoding="utf-8"))["services"]
    except json.JSONDecodeError:
        services = None
    lignes, vus, refuses = [], set(), set()
    for s in services or []:
        nom, cle = s["libelle"].strip(), nettoyer_libelle(s["libelle"])
        a = [r.regle for r in anomalies.itertuples() if r.libelle == nom]
        double = "DOUBLON" in a and cle in vus
        a = ["DOUBLON"] if double else [r for r in a if r != "DOUBLON"]
        vus.add(cle)
        f = faits.get(cle)
        lu = "" if s["capacite"] is None else str(s["capacite"])
        if a:
            refuses.add(s["citation"])
            lu = f"<del>{lu}</del>" if lu else lu
        if double or "CITATION_ABSENTE" in a or f is None:
            sort, lits = '<span class="rien">ligne écartée</span>', ""
        else:
            sort = {"AUTOMATIQUE": escape(f.specialite), "MANUEL": escape(f.specialite), "A_VERIFIER": '<span class="douteux">à vérifier</span>'}.get(
                f.statut, '<span class="rien">non déterminée</span>')
            lits = '<span class="rien">inconnu</span>' if pd.isna(f.lits_declares) else int(f.lits_declares)
        motif = f"<small>{escape(MOTIFS[a[0]])}</small>" if a else ""
        lignes.append(f'<tr><td>{escape(nom)}{motif}</td><td class="n">{lu}</td><td>{sort}</td><td class="n">{lits}</td></tr>')
    with gauche:
        st.markdown("**Le document**")
        prouve = {s["citation"] for s in services or []}
        feuille = "\n".join(f'<span class="{"ko" if l in refuses else "ok"}">{escape(l)}</span>' if l in prouve else escape(l) for l in texte.rstrip().split("\n"))
        st.html(f'<div class="feuille">{feuille}</div>')
    with droite:
        st.markdown("**Ce qui arrive dans l'entrepôt**")
        if services is None:
            st.error("La réponse d'extraction est coupée au milieu : ce n'est pas un JSON valide. Le document est rejeté en entier et noté au journal.")
        else:
            st.html('<table class="suivi"><tr><th>Service lu</th><th class="n">Lits lus</th><th>Spécialité</th><th class="n">Lits gardés</th></tr>'
                    + "".join(lignes) + "</table>")
            st.caption(f"{len(anomalies) or 'Aucune'} anomalie{'s' if len(anomalies) > 1 else ''} sur ce document. Une valeur que le document ne prouve pas est effacée, jamais corrigée.")

# ------------------------------------------------------------------------------------------------ rapprochement
with rapprocher:
    alias, noms_specialites = referentiel()
    st.session_state.setdefault("nom", "Radiologie")

    def prendre_exemple():
        if st.session_state.exemple:
            st.session_state.nom, st.session_state.exemple = st.session_state.exemple, None

    libelle = st.text_input("Nom d'un service", key="nom", placeholder="Par exemple : Service de psychatrie 2")
    st.pills("Exemples", ["Radiologie", "Service de psychatrie 2", "Neurochirurgie", "Thanatologie", "Unité Bellevue"], key="exemple",
             on_change=prendre_exemple)
    if libelle.strip():
        _, score, avant = plus_proche.rapprocher(libelle, 0, plus_proche.references())
        code, statut, methode = methode_retenue([libelle])[libelle]
        titre = noms_specialites.get(code) or ("À vérifier par une personne" if statut == "A_VERIFIER" else "Non déterminée")
        raison = {"EXACT": "Nom connu du référentiel, après nettoyage.", "REGLE": "Le nom contient une spécialité connue.",
                  "DECISION": "Décision déjà prise par une personne."}.get(methode) or (
            "Faute de frappe probable : très proche d'un nom connu, et loin des autres." if statut == "AUTOMATIQUE" else
            "Ressemblance trop faible ou trop ambiguë pour décider seul." if statut == "A_VERIFIER" else "Rien d'assez proche dans le référentiel.")
        st.html(f'<div class="duo"><div><span>Le nom le plus ressemblant</span><b>{escape(avant or "Aucune")}</b>'
                f'<span>Score de Jaro-Winkler : {score} sur 100.</span></div>'
                f'<div><span>La méthode retenue</span><b>{escape(titre)}</b><span>{raison}</span></div></div>')
    c = table("""SELECT s.libelle_origine, p.nom AS specialite, c.statut, c.methode, c.score FROM
                 (SELECT DISTINCT libelle_origine, libelle_nettoye FROM service) s JOIN correspondance c ON c.libelle_nettoye = s.libelle_nettoye
                 LEFT JOIN specialite p ON p.code = c.code_specialite ORDER BY s.libelle_origine""")
    st.markdown(f"**Les {len(c)} noms du jeu de démonstration**")
    c["score"] = c.score.map(lambda v: "" if pd.isna(v) else str(int(v)))
    st.dataframe(c.replace({"AUTOMATIQUE": "automatique", "A_VERIFIER": "à vérifier", "INCONNU": "inconnu", "EXACT": "nom exact", "REGLE": "règle",
                            "SIMILARITE": "similarité"}), hide_index=True, width="stretch",
                 column_config={"libelle_origine": "Nom d'origine", "specialite": "Spécialité", "statut": "Décision", "methode": "Méthode", "score": st.column_config.TextColumn("Score", width="small")})

# ------------------------------------------------------------------------------------------------ analyses
with analyser:
    requetes = {nom: (question, sql) for nom, question, sql in analyses()}
    naif = table(requetes["erreur_de_somme"][1]).iloc[0]
    actuelle, somme = (f"{v:,}".replace(",", "\u202f") for v in (naif.capacite_actuelle, naif.somme_de_tous_les_releves))
    st.markdown(f"Dernière capacité connue de chaque service : **{actuelle} lits**. Additionner tous les relevés donnerait {somme} lits : "
                "les mêmes lits, comptés en 2024 puis en 2025.")
    nom = st.selectbox("Question", [n for n in requetes if n != "erreur_de_somme"], format_func=lambda n: requetes[n][0])
    question, sql = requetes[nom]
    df = table(sql)
    axes = {"capacite_par_hopital": ("nom", "lits", "Lits déclarés"), "capacite_par_specialite": ("specialite", "lits", "Lits déclarés"),
            "evolution": ("specialite", "ecart", "Lits gagnés ou perdus entre 2024 et 2025"), "completude": ("nom", "completude_pct", "Capacités connues, en %")}
    if nom in axes:
        y, x, t = axes[nom]
        barres = alt.Chart(df).mark_bar(size=17).encode(
            y=alt.Y(y, sort=None, title=None, axis=alt.Axis(labelLimit=320, ticks=False, domain=False, labelColor=ENCRE)),
            x=alt.X(x, title=t, scale=alt.Scale(padding=12 if nom == "evolution" else 0), axis=alt.Axis(grid=True, gridColor="#DDE7E3", tickMinStep=1, tickCount=6)),
            color=alt.condition(alt.datum[x] >= 0, alt.value(VERT), alt.value(GRIS)), tooltip=list(df.columns))
        st.altair_chart(barres.properties(height=26 * len(df) + 50).configure_view(stroke=None).configure_axis(labelFontSize=13, titleFontSize=13, titleFontWeight="normal"), width="stretch")
    st.dataframe(df.rename(columns=lambda c: c.replace("_", " ")), hide_index=True, width="stretch")
    with st.expander("La requête SQL"):
        st.code(sql, language="sql")

st.caption("Établissements, villes et chiffres fictifs. Base de démonstration : DuckDB, avec les scripts Oracle traduits automatiquement.")
