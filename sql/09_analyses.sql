-- Questions métier posées à l'entrepôt. Une ligne « -- @nom | question » précède chaque requête.

-- @capacite_par_hopital | Combien de lits déclarés dans chaque établissement ?
SELECT h.nom, h.categorie, g.ville, SUM(c.lits_declares) AS lits, COUNT(*) AS services_avec_capacite
FROM v_capacite_actuelle c
JOIN dim_hopital h ON h.cle_hopital = c.cle_hopital
JOIN dim_geographie g ON g.cle_geographie = c.cle_geographie
GROUP BY h.nom, h.categorie, g.ville
ORDER BY lits DESC, h.nom;

-- @capacite_par_specialite | Quelles spécialités ont le plus de lits, et dans combien d'établissements ?
SELECT s.specialite, SUM(c.lits_declares) AS lits, COUNT(DISTINCT c.cle_hopital) AS etablissements,
       COUNT(DISTINCT s.libelle_origine) AS noms_differents
FROM v_capacite_actuelle c
JOIN dim_service s ON s.cle_service = c.cle_service
GROUP BY s.specialite
ORDER BY lits DESC, s.specialite;

-- @offre_cardiologie | Où trouver de la cardiologie ?
SELECT g.region, g.ville, h.nom AS hopital, s.libelle_origine AS service, c.lits_declares AS lits
FROM dim_service s
JOIN (SELECT DISTINCT cle_service, cle_hopital, cle_geographie FROM fait_capacite) f ON f.cle_service = s.cle_service
JOIN dim_hopital h ON h.cle_hopital = f.cle_hopital
JOIN dim_geographie g ON g.cle_geographie = f.cle_geographie
LEFT JOIN v_capacite_actuelle c ON c.cle_service = s.cle_service
WHERE s.specialite = 'Cardiologie'
ORDER BY g.region, g.ville, h.nom, s.libelle_origine;

-- @evolution | Comment la capacité change-t-elle, à services comparables ?
SELECT s.specialite, SUM(a.lits_declares) AS lits_2024, SUM(b.lits_declares) AS lits_2025,
       SUM(b.lits_declares) - SUM(a.lits_declares) AS ecart, COUNT(*) AS services_compares
FROM fait_capacite a
JOIN dim_date da ON da.cle_date = a.cle_date AND da.annee = 2024
JOIN fait_capacite b ON b.cle_service = a.cle_service
JOIN dim_date db ON db.cle_date = b.cle_date AND db.annee = 2025
JOIN dim_service s ON s.cle_service = a.cle_service
WHERE a.lits_declares IS NOT NULL AND b.lits_declares IS NOT NULL
GROUP BY s.specialite
ORDER BY ecart DESC, s.specialite;

-- @completude | Quelle part des capacités est connue, par établissement ?
SELECT h.nom, COUNT(*) AS releves, COUNT(f.lits_declares) AS capacites_connues,
       ROUND(100 * COUNT(f.lits_declares) / COUNT(*)) AS completude_pct
FROM fait_capacite f
JOIN dim_hopital h ON h.cle_hopital = f.cle_hopital
GROUP BY h.nom
ORDER BY completude_pct, h.nom;

-- @erreur_de_somme | Pourquoi ne pas additionner les années ?
SELECT x.somme_de_tous_les_releves, y.capacite_actuelle
FROM (SELECT SUM(lits_declares) AS somme_de_tous_les_releves FROM fait_capacite) x
CROSS JOIN (SELECT SUM(lits_declares) AS capacite_actuelle FROM v_capacite_actuelle) y;

-- @a_verifier | Quels noms attendent une décision humaine ?
SELECT c.libelle_nettoye, c.score, c.alias_retenu AS ressemble_a, p.nom AS suggestion
FROM correspondance c
LEFT JOIN specialite p ON p.code = c.suggestion
WHERE c.statut = 'A_VERIFIER'
ORDER BY c.score DESC, c.libelle_nettoye;
