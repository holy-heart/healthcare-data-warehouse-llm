# Entrepôt de données hospitalières

**Combien de lits, dans quel service, dans quel hôpital ?** L'information existe, mais chaque établissement l'écrit à sa façon : une fiche, un tableau, un rapport. Ce projet lit ces documents, vérifie ce qui en est extrait et le range dans un entrepôt de données que l'on peut interroger en SQL.

![Un document à gauche, ce qui arrive dans l'entrepôt à droite. Une capacité à zéro est effacée, un service inventé est écarté](docs/images/suivre_un_document.png)

À gauche, le document. À droite, ce qui est gardé. Un service absent du document est écarté, un zéro qui voulait dire « inconnu » est effacé, et « psychatrie » est reconnue malgré la faute.

*Les hôpitaux de cette démonstration sont fictifs.*

## Le piège : deux noms qui se ressemblent

Pour comparer des hôpitaux, il faut savoir que « Maternité » et « Gynécologie-obstétrique » parlent de la même spécialité. Le plus simple serait de choisir le nom le plus ressemblant, avec un score de Jaro-Winkler, sur 100. Cela ne suffit pas, même avec un seuil : deux spécialités différentes peuvent avoir des noms presque identiques.

| Nom dans le document | Nom le plus proche | Score | Méthode retenue | Pourquoi |
|---|---|---|---|---|
| Radiologie | Cardiologie | 94 | **Imagerie médicale** | nom connu du référentiel |
| Neurochirurgie | Neurologie | 85 | **Neurochirurgie** | nom connu du référentiel |
| Service de psychatrie 2 | Psychiatrie | 94 | **Psychiatrie** | faute de frappe, loin des autres noms |
| Thanatologie | Oncologie | 79 | **à vérifier** | ressemblance insuffisante |
| Unité Bellevue | Blanchisserie | 64 | **non déterminée** | rien d'assez proche |

La méthode retenue cherche d'abord un nom connu, puis une spécialité citée en toutes lettres. Jaro-Winkler ne sert qu'aux fautes de frappe, et seulement si le score atteint 94 et dépasse le deuxième candidat d'au moins 3 points. Le reste attend une décision humaine.

![Sur 499 noms, choisir le plus proche se trompe 289 fois, la méthode retenue une seule fois](docs/images/rapprochement.png)

Sur 499 noms de services réels, la précision passe de 42 % à 99,7 % et le rappel de 54 % à 96 %. Ce résultat est optimiste : le référentiel a été écrit après lecture de ces noms, et la bonne réponse de chacun n'a été notée qu'une fois, sans deuxième relecteur. Les noms eux-mêmes ne sont pas publiés ; les totaux sont dans [`mesures_noms_reels.json`](resultats/mesures_noms_reels.json).

Un service garde toujours son nom d'origine. « Cardiologie Nord » et « Cardiologie Sud » ont la même spécialité, mais restent deux services, avec chacun leurs lits.

## Le parcours d'une donnée

![Du document à l'entrepôt en étoile, en six étapes](docs/images/architecture.png)

1. **Extraction.** Un LLM transforme le document en JSON et recopie, pour chaque service, la ligne qui le prouve ([`extraction.py`](entrepot_hospitalier/extraction.py)).
2. **Contrôle de preuve.** Une citation introuvable fait rejeter la ligne. Un nombre qui n'est pas dans la citation est effacé, jamais deviné.
3. **Nettoyage.** Les capacités nulles ou négatives et les doublons sont écartés, et notés dans un journal. Les téléphones sont mis au même format ([`04_alimentation.sql`](sql/04_alimentation.sql)).
4. **Spécialité.** Le nom est rapproché du référentiel, avec la méthode et le score ([`05_rapprochement.sql`](sql/05_rapprochement.sql)).
5. **Entrepôt.** Les données sont chargées dans un modèle en étoile, puis onze contrôles vérifient que rien ne s'est perdu ([`08_controles.sql`](sql/08_controles.sql)).

Le jeu de démonstration contient 25 erreurs glissées exprès : services inventés, zéros en trop, doublons, réponse coupée. Les 25 sont retrouvées, sans fausse alerte. Un test automatique le vérifie.

## Le modèle en étoile

![Table de faits fait_capacite entourée de cinq dimensions](docs/images/modele_etoile.png)

Une capacité est un état, pas un flux. Les lits de 2024 et de 2025 ne s'additionnent pas, sinon chaque lit compte deux fois : 5 234 au lieu de 2 773 dans la démonstration. La vue `v_capacite_actuelle` garde la dernière valeur connue de chaque service.

La mesure s'appelle `lits_declares` parce que c'est tout ce que disent les documents. Ils ne donnent ni les lits libres, ni le taux d'occupation, et l'entrepôt ne les invente pas.

<details>
<summary>Le modèle relationnel, en amont de l'étoile</summary>

![Dépôt brut, base opérationnelle, correspondances et référentiel](docs/images/modele_relationnel.png)

</details>

## Les questions qu'on peut lui poser

![Lits déclarés par établissement dans la démonstration](docs/images/interroger_l_entrepot.png)

Combien de lits par hôpital ou par spécialité ? Où trouver de la cardiologie ? Qu'est-ce qui a changé entre 2024 et 2025, à services comparables ? Quelle part des capacités est connue ? Les requêtes sont dans [`09_analyses.sql`](sql/09_analyses.sql), leurs réponses dans [`resultats/`](resultats).

## Essayer

Il faut Python 3.11 ou plus récent. Ni Oracle, ni clé, ni connexion à un modèle.

```bash
pip install -r requirements.txt
python -m entrepot_hospitalier.pipeline
streamlit run app/application.py
```

La deuxième commande lit les 22 documents et écrit les résultats en une seconde environ. La troisième ouvre l'application des captures ci-dessus. `python -m pytest` lance les tests.

**Avec un vrai modèle.** Copiez `env.example` en `.env`, indiquez un modèle, par exemple un modèle local avec [Ollama](https://ollama.com), puis lancez `python -m entrepot_hospitalier.pipeline --extraction llm`.

**Avec Oracle.** Renseignez la connexion dans `.env`, installez `oracledb`, puis lancez `python -m entrepot_hospitalier.pipeline --base oracle`. Pour essayer sans rien installer, `python scripts/preparer_verification_oracle.py` réunit tout dans un seul fichier à coller dans [FreeSQL](https://freesql.com), l'Oracle gratuit en ligne.

## Ce qui est vérifié, ce qui ne l'est pas

- **Le SQL** est écrit pour Oracle. Ici, il s'exécute dans DuckDB après une traduction automatique. Cela vérifie la logique des requêtes, pas leur exécution dans Oracle.
- **Le PL/SQL** de ce dépôt (fonctions et déclencheurs) reste à exécuter dans Oracle. La démonstration utilise les mêmes fonctions écrites en Python, et [`99_verification_oracle.sql`](sql/99_verification_oracle.sql) permet de comparer les deux dans Oracle.
- **Les extractions de la démonstration** sont des exemples écrits par un script, pas des réponses de LLM. L'appel au modèle est testé avec un faux serveur ; la qualité d'un vrai modèle n'a pas été mesurée.

## Contexte

Ce dépôt s'appuie sur un projet de master mené à six. L'équipe partait de vrais PDF et de pages web, lus avec de l'OCR si besoin. Un LLM en tirait les services de chaque hôpital grâce à une recherche vectorielle, et la base Oracle obtenue était réunie avec une seconde base : 35 établissements et 538 services en tout. J'y ai construit la base Oracle, ses déclencheurs et son dictionnaire de données, puis la fusion des deux bases.

Ce que l'on trouve ici est ma propre version de la chaîne complète, avec des documents fictifs. Les données réelles et le code d'extraction de l'équipe n'y sont pas.
