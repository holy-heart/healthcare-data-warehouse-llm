-- Déclencheurs de nettoyage.
-- Le chargement nettoie déjà les données ; ils protègent la base si quelqu'un insère une ligne à la main.

CREATE OR REPLACE TRIGGER trg_hopital_nettoyage
BEFORE INSERT OR UPDATE ON hopital
FOR EACH ROW
BEGIN
  :NEW.nom         := TRIM(:NEW.nom);
  :NEW.nom_nettoye := pkg_texte.nettoyer_libelle(:NEW.nom);
  :NEW.email       := LOWER(TRIM(:NEW.email));
  :NEW.telephone   := pkg_texte.nettoyer_telephone(:NEW.telephone);
END;
/

CREATE OR REPLACE TRIGGER trg_service_nettoyage
BEFORE INSERT OR UPDATE ON service
FOR EACH ROW
BEGIN
  :NEW.libelle_origine := TRIM(:NEW.libelle_origine);
  :NEW.libelle_nettoye := pkg_texte.nettoyer_libelle(:NEW.libelle_origine);
END;
/
