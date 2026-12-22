# Données

**`referentiel/`** : 77 spécialités, les noms sous lesquels on les rencontre (`alias.csv`) et les seuils du rapprochement. `exact_seulement = O` réserve un alias trop vague, comme « chirurgie », aux noms strictement identiques.

**`demo/`** : jeu entièrement fictif, créé par `scripts/generer_demo.py` avec une graine fixe. Villes, hôpitaux et chiffres sont inventés ; les numéros de téléphone appartiennent à une plage réservée à la fiction.

| Fichier | Contenu |
|---|---|
| `documents/` | 22 documents, trois présentations différentes, 2024 et 2025 |
| `extractions/` | le JSON qu'un modèle aurait pu rendre. **Aucun modèle n'a été appelé** |
| `erreurs_introduites.csv` | les 25 erreurs glissées exprès, à retrouver |
| `libelles_annotes.csv` | la bonne spécialité de chaque nom de service |
| `decisions.csv` | les décisions prises à la main ; elles passent avant tout calcul |

## Utiliser vos documents

Créez un dossier `donnees/prive/`, ignoré par Git, avec les textes dans `documents/`, un `documents.csv`, un `communes.csv` et un `decisions.csv` construits comme ceux de `demo/`. Puis :

```bash
python -m entrepot_hospitalier.pipeline --extraction llm --dossier donnees/prive
```
