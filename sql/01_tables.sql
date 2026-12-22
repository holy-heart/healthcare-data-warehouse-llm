-- Tables de travail : dépôt brut, référentiel, base opérationnelle, journal.
-- Oracle 19c ou plus récent, dans un schéma vide.

-- ------------------------------------------------------------------ dépôt : ce que l'extraction a donné, sans correction
CREATE TABLE depot_document (
  id_document    NUMBER(10) CONSTRAINT pk_depot_document PRIMARY KEY,
  nom_fichier    VARCHAR2(200) NOT NULL,
  date_document  DATE NOT NULL,
  origine        VARCHAR2(60) NOT NULL,
  empreinte      VARCHAR2(64) NOT NULL,
  CONSTRAINT uq_depot_document UNIQUE (nom_fichier)
);

CREATE TABLE depot_etablissement (
  id_document      NUMBER(10) CONSTRAINT pk_depot_etablissement PRIMARY KEY,
  nom              VARCHAR2(200) NOT NULL,
  categorie        VARCHAR2(60),
  adresse          VARCHAR2(200),
  code_postal      VARCHAR2(10),
  ville            VARCHAR2(80),
  telephone        VARCHAR2(60),
  email            VARCHAR2(120),
  capacite_totale  NUMBER(10),
  CONSTRAINT fk_depot_etab_document FOREIGN KEY (id_document) REFERENCES depot_document (id_document)
);

CREATE TABLE depot_service (
  id_document  NUMBER(10) NOT NULL,
  rang         NUMBER(5) NOT NULL,
  libelle      VARCHAR2(300),
  capacite     NUMBER(10),
  citation     VARCHAR2(1000),
  CONSTRAINT pk_depot_service PRIMARY KEY (id_document, rang),
  CONSTRAINT fk_depot_service_document FOREIGN KEY (id_document) REFERENCES depot_document (id_document)
);

-- ------------------------------------------------------------------ référentiel
CREATE TABLE commune (
  code_postal  VARCHAR2(10) CONSTRAINT pk_commune PRIMARY KEY,
  ville        VARCHAR2(80) NOT NULL,
  region       VARCHAR2(80) NOT NULL
);

CREATE TABLE specialite (
  code     VARCHAR2(5) CONSTRAINT pk_specialite PRIMARY KEY,
  nom      VARCHAR2(80) NOT NULL,
  famille  VARCHAR2(40) NOT NULL,
  CONSTRAINT uq_specialite UNIQUE (nom)
);

CREATE TABLE alias_specialite (
  alias            VARCHAR2(80) CONSTRAINT pk_alias PRIMARY KEY,
  code_specialite  VARCHAR2(5) NOT NULL,
  exact_seulement  VARCHAR2(1) NOT NULL,
  CONSTRAINT fk_alias_specialite FOREIGN KEY (code_specialite) REFERENCES specialite (code),
  CONSTRAINT ck_alias_exact CHECK (exact_seulement IN ('O', 'N'))
);

-- Décisions prises par une personne sur les cas « à vérifier ». Elles passent avant tout calcul.
CREATE TABLE decision_manuelle (
  libelle_nettoye  VARCHAR2(300) CONSTRAINT pk_decision PRIMARY KEY,
  code_specialite  VARCHAR2(5),
  motif            VARCHAR2(200) NOT NULL,
  CONSTRAINT fk_decision_specialite FOREIGN KEY (code_specialite) REFERENCES specialite (code)
);

CREATE TABLE parametre (
  nom     VARCHAR2(40) CONSTRAINT pk_parametre PRIMARY KEY,
  valeur  NUMBER(10) NOT NULL
);

-- ------------------------------------------------------------------ base opérationnelle
CREATE TABLE hopital (
  id_hopital   NUMBER(10) CONSTRAINT pk_hopital PRIMARY KEY,
  nom_nettoye  VARCHAR2(200) NOT NULL,
  nom          VARCHAR2(200) NOT NULL,
  categorie    VARCHAR2(60),
  adresse      VARCHAR2(200),
  code_postal  VARCHAR2(10) NOT NULL,
  telephone    VARCHAR2(20),
  email        VARCHAR2(120),
  CONSTRAINT uq_hopital UNIQUE (nom_nettoye, code_postal),
  CONSTRAINT fk_hopital_commune FOREIGN KEY (code_postal) REFERENCES commune (code_postal)
);

-- Un service physique dans un hôpital. Le nom est unique par hôpital : deux établissements peuvent avoir chacun leurs « Urgences ».
CREATE TABLE service (
  id_service       NUMBER(10) CONSTRAINT pk_service PRIMARY KEY,
  id_hopital       NUMBER(10) NOT NULL,
  libelle_origine  VARCHAR2(300) NOT NULL,
  libelle_nettoye  VARCHAR2(300) NOT NULL,
  CONSTRAINT uq_service UNIQUE (id_hopital, libelle_nettoye),
  CONSTRAINT fk_service_hopital FOREIGN KEY (id_hopital) REFERENCES hopital (id_hopital)
);

-- Capacité d'un service lue dans un document. NULL : le document ne la donne pas.
CREATE TABLE releve_capacite (
  id_service   NUMBER(10) NOT NULL,
  id_document  NUMBER(10) NOT NULL,
  lits         NUMBER(10),
  CONSTRAINT pk_releve PRIMARY KEY (id_service, id_document),
  CONSTRAINT ck_releve_lits CHECK (lits > 0),
  CONSTRAINT fk_releve_service FOREIGN KEY (id_service) REFERENCES service (id_service),
  CONSTRAINT fk_releve_document FOREIGN KEY (id_document) REFERENCES depot_document (id_document)
);

-- Spécialité trouvée pour chaque libellé, avec la preuve : méthode, score, alias retenu.
CREATE TABLE correspondance (
  libelle_nettoye  VARCHAR2(300) CONSTRAINT pk_correspondance PRIMARY KEY,
  code_specialite  VARCHAR2(5),
  statut           VARCHAR2(12) NOT NULL,
  methode          VARCHAR2(12) NOT NULL,
  score            NUMBER(3),
  ecart            NUMBER(3),
  alias_retenu     VARCHAR2(80),
  suggestion       VARCHAR2(5),
  CONSTRAINT fk_correspondance_specialite FOREIGN KEY (code_specialite) REFERENCES specialite (code),
  CONSTRAINT ck_correspondance_statut CHECK (statut IN ('AUTOMATIQUE', 'A_VERIFIER', 'INCONNU', 'MANUEL')),
  CONSTRAINT ck_correspondance_methode CHECK (methode IN ('EXACT', 'REGLE', 'SIMILARITE', 'DECISION'))
);

-- ------------------------------------------------------------------ journal des anomalies et résultats des contrôles
CREATE TABLE anomalie (
  etape        VARCHAR2(20) NOT NULL,
  regle        VARCHAR2(40) NOT NULL,
  nom_fichier  VARCHAR2(200) NOT NULL,
  libelle      VARCHAR2(300),
  valeur       VARCHAR2(400),
  action       VARCHAR2(60) NOT NULL
);

CREATE TABLE controle (
  nom         VARCHAR2(120) CONSTRAINT pk_controle PRIMARY KEY,
  violations  NUMBER(10) NOT NULL
);
