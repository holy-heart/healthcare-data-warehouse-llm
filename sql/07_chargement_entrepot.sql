-- De la base opérationnelle à l'étoile. Rechargement complet.

DELETE FROM fait_capacite;
DELETE FROM dim_service;
DELETE FROM dim_hopital;
DELETE FROM dim_geographie;
DELETE FROM dim_date;
DELETE FROM dim_source;

INSERT INTO dim_geographie (cle_geographie, code_postal, ville, region)
SELECT ROW_NUMBER() OVER (ORDER BY code_postal), code_postal, ville, region
FROM commune;

INSERT INTO dim_hopital (cle_hopital, nom, categorie)
SELECT id_hopital, nom, COALESCE(categorie, 'Non renseignée')
FROM hopital;

INSERT INTO dim_service (cle_service, libelle_origine, specialite, famille, statut, methode, score)
SELECT s.id_service, s.libelle_origine, COALESCE(p.nom, 'Non déterminée'), COALESCE(p.famille, 'Non déterminée'),
       c.statut, c.methode, c.score
FROM service s
JOIN correspondance c ON c.libelle_nettoye = s.libelle_nettoye
LEFT JOIN specialite p ON p.code = c.code_specialite;

INSERT INTO dim_date (cle_date, jour, mois, annee)
SELECT EXTRACT(YEAR FROM jour) * 10000 + EXTRACT(MONTH FROM jour) * 100 + EXTRACT(DAY FROM jour),
       jour, EXTRACT(MONTH FROM jour), EXTRACT(YEAR FROM jour)
FROM (SELECT DISTINCT date_document AS jour FROM depot_document) d;

INSERT INTO dim_source (cle_source, nom_fichier, origine, empreinte)
SELECT id_document, nom_fichier, origine, empreinte
FROM depot_document;

INSERT INTO fait_capacite (cle_service, cle_hopital, cle_geographie, cle_date, cle_source, lits_declares)
SELECT r.id_service, h.id_hopital, g.cle_geographie, dd.cle_date, r.id_document, r.lits
FROM releve_capacite r
JOIN service s ON s.id_service = r.id_service
JOIN hopital h ON h.id_hopital = s.id_hopital
JOIN dim_geographie g ON g.code_postal = h.code_postal
JOIN depot_document d ON d.id_document = r.id_document
JOIN dim_date dd ON dd.jour = d.date_document;
