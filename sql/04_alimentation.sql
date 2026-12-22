-- Du dépôt à la base opérationnelle. Rechargement complet : relancer le script donne le même résultat.

DELETE FROM releve_capacite;
DELETE FROM service;
DELETE FROM hopital;
DELETE FROM anomalie WHERE etape = 'ALIMENTATION';

-- ------------------------------------------------------------------ 1. ce qui ne va pas est noté avant d'être écarté
INSERT INTO anomalie (etape, regle, nom_fichier, libelle, valeur, action)
SELECT 'ALIMENTATION',
       CASE WHEN s.capacite < 0 THEN 'CAPACITE_NEGATIVE' ELSE 'CAPACITE_ZERO' END,
       d.nom_fichier, TRIM(s.libelle), TO_CHAR(s.capacite), 'valeur effacée'
FROM depot_service s
JOIN depot_document d ON d.id_document = s.id_document
WHERE s.capacite <= 0;

INSERT INTO anomalie (etape, regle, nom_fichier, libelle, valeur, action)
SELECT 'ALIMENTATION', 'DOUBLON', d.nom_fichier, x.libelle, TO_CHAR(x.capacite), 'ligne ignorée'
FROM (
  SELECT s.id_document, TRIM(s.libelle) AS libelle, s.capacite,
         ROW_NUMBER() OVER (PARTITION BY s.id_document, pkg_texte.nettoyer_libelle(s.libelle) ORDER BY s.rang) AS occurrence
  FROM depot_service s
) x
JOIN depot_document d ON d.id_document = x.id_document
WHERE x.occurrence > 1;

-- Total déclaré plus petit que la somme des services : à regarder, rien n'est modifié.
INSERT INTO anomalie (etape, regle, nom_fichier, libelle, valeur, action)
SELECT 'ALIMENTATION', 'TOTAL_INCOHERENT', d.nom_fichier, NULL,
       TO_CHAR(e.capacite_totale) || ' < ' || TO_CHAR(t.somme), 'signalé'
FROM depot_etablissement e
JOIN depot_document d ON d.id_document = e.id_document
JOIN (
  SELECT id_document, SUM(lits) AS somme
  FROM (
    SELECT id_document, pkg_texte.nettoyer_libelle(libelle) AS cle, MAX(capacite) AS lits
    FROM depot_service WHERE capacite > 0
    GROUP BY id_document, pkg_texte.nettoyer_libelle(libelle)
  ) u
  GROUP BY id_document
) t ON t.id_document = e.id_document
WHERE e.capacite_totale < t.somme;

-- ------------------------------------------------------------------ 2. hôpitaux : la fiche la plus récente l'emporte
INSERT INTO hopital (id_hopital, nom_nettoye, nom, categorie, adresse, code_postal, telephone, email)
SELECT ROW_NUMBER() OVER (ORDER BY code_postal, nom_nettoye),
       nom_nettoye, nom, categorie, adresse, code_postal, telephone, email
FROM (
  SELECT pkg_texte.nettoyer_libelle(e.nom) AS nom_nettoye,
         TRIM(e.nom) AS nom,
         e.code_postal,
         -- une information absente du dernier document est reprise du précédent
         LAST_VALUE(e.categorie IGNORE NULLS) OVER (PARTITION BY pkg_texte.nettoyer_libelle(e.nom), e.code_postal ORDER BY d.date_document
           ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS categorie,
         e.adresse,
         pkg_texte.nettoyer_telephone(e.telephone) AS telephone,
         LAST_VALUE(LOWER(TRIM(e.email)) IGNORE NULLS) OVER (PARTITION BY pkg_texte.nettoyer_libelle(e.nom), e.code_postal ORDER BY d.date_document
           ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS email,
         ROW_NUMBER() OVER (PARTITION BY pkg_texte.nettoyer_libelle(e.nom), e.code_postal ORDER BY d.date_document DESC) AS recence
  FROM depot_etablissement e
  JOIN depot_document d ON d.id_document = e.id_document
) x
WHERE recence = 1;

-- ------------------------------------------------------------------ 3. services physiques
INSERT INTO service (id_service, id_hopital, libelle_origine, libelle_nettoye)
SELECT ROW_NUMBER() OVER (ORDER BY id_hopital, libelle_nettoye), id_hopital, libelle_origine, libelle_nettoye
FROM (
  SELECT h.id_hopital, TRIM(s.libelle) AS libelle_origine, pkg_texte.nettoyer_libelle(s.libelle) AS libelle_nettoye,
         ROW_NUMBER() OVER (PARTITION BY h.id_hopital, pkg_texte.nettoyer_libelle(s.libelle)
                            ORDER BY d.date_document DESC, s.rang) AS recence
  FROM depot_service s
  JOIN depot_document d ON d.id_document = s.id_document
  JOIN depot_etablissement e ON e.id_document = s.id_document
  JOIN hopital h ON h.nom_nettoye = pkg_texte.nettoyer_libelle(e.nom) AND h.code_postal = e.code_postal
  WHERE pkg_texte.nettoyer_libelle(s.libelle) IS NOT NULL
) x
WHERE recence = 1;

-- ------------------------------------------------------------------ 4. une capacité par service et par document
INSERT INTO releve_capacite (id_service, id_document, lits)
SELECT id_service, id_document, CASE WHEN capacite > 0 THEN capacite END
FROM (
  SELECT v.id_service, s.id_document, s.capacite,
         ROW_NUMBER() OVER (PARTITION BY v.id_service, s.id_document ORDER BY s.rang) AS occurrence
  FROM depot_service s
  JOIN depot_etablissement e ON e.id_document = s.id_document
  JOIN hopital h ON h.nom_nettoye = pkg_texte.nettoyer_libelle(e.nom) AND h.code_postal = e.code_postal
  JOIN service v ON v.id_hopital = h.id_hopital AND v.libelle_nettoye = pkg_texte.nettoyer_libelle(s.libelle)
) x
WHERE occurrence = 1;
