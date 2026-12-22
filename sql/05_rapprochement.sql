-- Quelle spécialité pour chaque nom de service ? Du plus sûr au moins sûr ; chaque étape ne traite que ce qui reste.
-- Le service garde son nom d'origine : seule la spécialité est ajoutée, dans la table correspondance.

DELETE FROM correspondance;

-- 1. Une personne a déjà tranché.
INSERT INTO correspondance (libelle_nettoye, code_specialite, statut, methode, score, ecart, alias_retenu, suggestion)
SELECT DISTINCT s.libelle_nettoye, d.code_specialite, 'MANUEL', 'DECISION', NULL, NULL, NULL, NULL
FROM service s
JOIN decision_manuelle d ON d.libelle_nettoye = s.libelle_nettoye;

-- 2. Le nom est exactement un alias connu.
INSERT INTO correspondance (libelle_nettoye, code_specialite, statut, methode, score, ecart, alias_retenu, suggestion)
SELECT DISTINCT s.libelle_nettoye, a.code_specialite, 'AUTOMATIQUE', 'EXACT', 100, NULL, a.alias, NULL
FROM service s
JOIN alias_specialite a ON a.alias = s.libelle_nettoye
WHERE NOT EXISTS (SELECT 1 FROM correspondance c WHERE c.libelle_nettoye = s.libelle_nettoye);

-- 3. Le nom contient un alias en mots entiers. Le premier cité l'emporte, puis le plus long :
--    « cardiologie hypertension arterielle » -> cardiologie ; « chirurgie vasculaire et angiologie » -> chirurgie vasculaire.
--    Les variantes ' d' et ' l' rattrapent les apostrophes perdues (« service danesthesie »).
INSERT INTO correspondance (libelle_nettoye, code_specialite, statut, methode, score, ecart, alias_retenu, suggestion)
SELECT libelle_nettoye, code_specialite, 'AUTOMATIQUE', 'REGLE', NULL, NULL, alias, NULL
FROM (
  SELECT p.libelle_nettoye, p.code_specialite, p.alias,
         ROW_NUMBER() OVER (PARTITION BY p.libelle_nettoye ORDER BY p.position, LENGTH(p.alias) DESC, p.alias) AS rang
  FROM (
    SELECT l.libelle_nettoye, a.code_specialite, a.alias,
           CASE WHEN INSTR(' ' || l.libelle_nettoye || ' ', ' ' || a.alias || ' ') > 0
                THEN INSTR(' ' || l.libelle_nettoye || ' ', ' ' || a.alias || ' ')
                WHEN INSTR(' ' || l.libelle_nettoye || ' ', ' d' || a.alias || ' ') > 0
                THEN INSTR(' ' || l.libelle_nettoye || ' ', ' d' || a.alias || ' ')
                ELSE INSTR(' ' || l.libelle_nettoye || ' ', ' l' || a.alias || ' ') END AS position
    FROM (SELECT DISTINCT libelle_nettoye FROM service) l
    CROSS JOIN alias_specialite a
    WHERE a.exact_seulement = 'N'
      AND NOT EXISTS (SELECT 1 FROM correspondance c WHERE c.libelle_nettoye = l.libelle_nettoye)
  ) p
  WHERE p.position > 0
) r
WHERE rang = 1;

-- 4. Jaro-Winkler, pour les fautes de frappe seulement. Automatique si le score est très haut ET s'il devance
--    nettement la deuxième spécialité ; sinon une personne doit vérifier.
INSERT INTO correspondance (libelle_nettoye, code_specialite, statut, methode, score, ecart, alias_retenu, suggestion)
SELECT n.libelle_nettoye,
       CASE WHEN n.score >= pa.valeur AND n.ecart >= pe.valeur THEN n.code_specialite END,
       CASE WHEN n.score >= pa.valeur AND n.ecart >= pe.valeur THEN 'AUTOMATIQUE'
            WHEN n.score >= pv.valeur THEN 'A_VERIFIER'
            ELSE 'INCONNU' END,
       'SIMILARITE', n.score, n.ecart, n.alias,
       CASE WHEN n.score >= pv.valeur AND NOT (n.score >= pa.valeur AND n.ecart >= pe.valeur) THEN n.code_specialite END
FROM (
  SELECT m.libelle_nettoye, m.code_specialite, m.alias, m.score,
         ROW_NUMBER() OVER (PARTITION BY m.libelle_nettoye ORDER BY m.score DESC, m.code_specialite) AS rang,
         m.score - LEAD(m.score) OVER (PARTITION BY m.libelle_nettoye ORDER BY m.score DESC, m.code_specialite) AS ecart
  FROM (
    -- meilleur alias de chaque spécialité
    SELECT b.libelle_nettoye, b.code_specialite, b.alias, b.score,
           ROW_NUMBER() OVER (PARTITION BY b.libelle_nettoye, b.code_specialite ORDER BY b.score DESC, b.alias) AS rang_alias
    FROM (
      SELECT l.libelle_nettoye, a.code_specialite, a.alias,
             pkg_texte.score_similarite(pkg_texte.racine_libelle(l.libelle_nettoye), a.alias) AS score
      FROM (SELECT DISTINCT libelle_nettoye FROM service) l
      CROSS JOIN alias_specialite a
      WHERE NOT EXISTS (SELECT 1 FROM correspondance c WHERE c.libelle_nettoye = l.libelle_nettoye)
    ) b
  ) m
  WHERE m.rang_alias = 1
) n
JOIN parametre pa ON pa.nom = 'SEUIL_AUTOMATIQUE'
JOIN parametre pv ON pv.nom = 'SEUIL_VERIFICATION'
JOIN parametre pe ON pe.nom = 'ECART_MINIMAL'
WHERE n.rang = 1;
