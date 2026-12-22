-- Entrepôt en étoile.
-- Grain de FAIT_CAPACITE : un service physique, vu dans un document daté.

CREATE TABLE dim_geographie (
  cle_geographie  NUMBER(10) CONSTRAINT pk_dim_geographie PRIMARY KEY,
  code_postal     VARCHAR2(10) NOT NULL,
  ville           VARCHAR2(80) NOT NULL,
  region          VARCHAR2(80) NOT NULL
);

CREATE TABLE dim_hopital (
  cle_hopital  NUMBER(10) CONSTRAINT pk_dim_hopital PRIMARY KEY,
  nom          VARCHAR2(200) NOT NULL,
  categorie    VARCHAR2(60) NOT NULL
);

CREATE TABLE dim_service (
  cle_service      NUMBER(10) CONSTRAINT pk_dim_service PRIMARY KEY,
  libelle_origine  VARCHAR2(300) NOT NULL,
  specialite       VARCHAR2(80) NOT NULL,
  famille          VARCHAR2(40) NOT NULL,
  statut           VARCHAR2(12) NOT NULL,
  methode          VARCHAR2(12) NOT NULL,
  score            NUMBER(3)
);

CREATE TABLE dim_date (
  cle_date   NUMBER(8) CONSTRAINT pk_dim_date PRIMARY KEY,
  jour       DATE NOT NULL,
  mois       NUMBER(2) NOT NULL,
  annee      NUMBER(4) NOT NULL
);

CREATE TABLE dim_source (
  cle_source   NUMBER(10) CONSTRAINT pk_dim_source PRIMARY KEY,
  nom_fichier  VARCHAR2(200) NOT NULL,
  origine      VARCHAR2(60) NOT NULL,
  empreinte    VARCHAR2(64) NOT NULL
);

CREATE TABLE fait_capacite (
  cle_service     NUMBER(10) NOT NULL,
  cle_hopital     NUMBER(10) NOT NULL,
  cle_geographie  NUMBER(10) NOT NULL,
  cle_date        NUMBER(8) NOT NULL,
  cle_source      NUMBER(10) NOT NULL,
  lits_declares   NUMBER(10),
  CONSTRAINT pk_fait_capacite PRIMARY KEY (cle_service, cle_source),
  CONSTRAINT fk_fait_service FOREIGN KEY (cle_service) REFERENCES dim_service (cle_service),
  CONSTRAINT fk_fait_hopital FOREIGN KEY (cle_hopital) REFERENCES dim_hopital (cle_hopital),
  CONSTRAINT fk_fait_geographie FOREIGN KEY (cle_geographie) REFERENCES dim_geographie (cle_geographie),
  CONSTRAINT fk_fait_date FOREIGN KEY (cle_date) REFERENCES dim_date (cle_date),
  CONSTRAINT fk_fait_source FOREIGN KEY (cle_source) REFERENCES dim_source (cle_source)
);

-- Une capacité est un état, pas un flux : les lits de 2024 et de 2025 ne s'additionnent pas.
-- Cette vue garde la dernière capacité connue de chaque service ; elle, on peut la sommer.
CREATE VIEW v_capacite_actuelle AS
SELECT cle_service, cle_hopital, cle_geographie, cle_date, lits_declares
FROM (
  SELECT f.cle_service, f.cle_hopital, f.cle_geographie, f.cle_date, f.lits_declares,
         ROW_NUMBER() OVER (PARTITION BY f.cle_service ORDER BY f.cle_date DESC, f.cle_source DESC) AS recence
  FROM fait_capacite f
  WHERE f.lits_declares IS NOT NULL
) x
WHERE recence = 1;
