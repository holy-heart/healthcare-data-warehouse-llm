-- Contrôles de qualité. Chaque ligne compte des violations : zéro partout veut dire que le chargement est cohérent.

DELETE FROM controle;

INSERT INTO controle (nom, violations)
SELECT 'Chaque service appartient à un hôpital', COUNT(*)
FROM service s LEFT JOIN hopital h ON h.id_hopital = s.id_hopital WHERE h.id_hopital IS NULL;

INSERT INTO controle (nom, violations)
SELECT 'Le nom d''origine de chaque service est conservé', COUNT(*)
FROM service s
WHERE NOT EXISTS (SELECT 1 FROM depot_service d WHERE TRIM(d.libelle) = s.libelle_origine);

INSERT INTO controle (nom, violations)
SELECT 'Chaque libellé a une seule correspondance', COUNT(*)
FROM (SELECT DISTINCT libelle_nettoye FROM service) s
LEFT JOIN correspondance c ON c.libelle_nettoye = s.libelle_nettoye
WHERE c.libelle_nettoye IS NULL;

INSERT INTO controle (nom, violations)
SELECT 'Aucune spécialité attribuée sans être automatique ou validée', COUNT(*)
FROM correspondance WHERE statut IN ('A_VERIFIER', 'INCONNU') AND code_specialite IS NOT NULL;

INSERT INTO controle (nom, violations)
SELECT 'Un rapprochement par similarité respecte le seuil', COUNT(*)
FROM correspondance c
JOIN parametre p ON p.nom = 'SEUIL_AUTOMATIQUE'
WHERE c.methode = 'SIMILARITE' AND c.statut = 'AUTOMATIQUE' AND c.score < p.valeur;

INSERT INTO controle (nom, violations)
SELECT 'Aucune capacité nulle ou négative', COUNT(*)
FROM fait_capacite WHERE lits_declares <= 0;

INSERT INTO controle (nom, violations)
SELECT 'Aucun relevé perdu ni ajouté entre la base et l''entrepôt', ABS(a.n - b.n)
FROM (SELECT COUNT(*) AS n FROM releve_capacite) a
CROSS JOIN (SELECT COUNT(*) AS n FROM fait_capacite) b;

INSERT INTO controle (nom, violations)
SELECT 'Même nombre de lits dans la base et dans l''entrepôt', ABS(a.n - b.n)
FROM (SELECT COALESCE(SUM(lits), 0) AS n FROM releve_capacite) a
CROSS JOIN (SELECT COALESCE(SUM(lits_declares), 0) AS n FROM fait_capacite) b;

INSERT INTO controle (nom, violations)
SELECT 'Une seule capacité actuelle par service', COUNT(*)
FROM (SELECT cle_service FROM v_capacite_actuelle GROUP BY cle_service HAVING COUNT(*) > 1) x;

INSERT INTO controle (nom, violations)
SELECT 'Chaque fait remonte à un document existant', COUNT(*)
FROM fait_capacite f LEFT JOIN dim_source s ON s.cle_source = f.cle_source WHERE s.cle_source IS NULL;

INSERT INTO controle (nom, violations)
SELECT 'Un seul hôpital par nom et par commune', COUNT(*)
FROM (SELECT nom_nettoye, code_postal FROM hopital GROUP BY nom_nettoye, code_postal HAVING COUNT(*) > 1) x;
