-- Fonctions de texte, appelées par les scripts 03 à 05.
-- La démonstration locale utilise les mêmes fonctions écrites en Python (entrepot_hospitalier/texte.py).

CREATE OR REPLACE PACKAGE pkg_texte AS
  FUNCTION nettoyer_libelle(p_libelle IN VARCHAR2) RETURN VARCHAR2 DETERMINISTIC;
  FUNCTION racine_libelle(p_libelle IN VARCHAR2) RETURN VARCHAR2 DETERMINISTIC;
  FUNCTION nettoyer_telephone(p_telephone IN VARCHAR2) RETURN VARCHAR2 DETERMINISTIC;
  FUNCTION score_similarite(p_a IN VARCHAR2, p_b IN VARCHAR2) RETURN NUMBER DETERMINISTIC;
END pkg_texte;
/

CREATE OR REPLACE PACKAGE BODY pkg_texte AS

  c_accents CONSTANT VARCHAR2(60 CHAR) := 'àâäáãéèêëíìîïóòôöõúùûüçñÿ';
  c_lettres CONSTANT VARCHAR2(60 CHAR) := 'aaaaaeeeeiiiiooooouuuucny';

  -- « Service de Cardiologie  Sud » -> « cardiologie sud ». Le site est gardé : il distingue deux services physiques.
  FUNCTION nettoyer_libelle(p_libelle IN VARCHAR2) RETURN VARCHAR2 DETERMINISTIC IS
    v VARCHAR2(4000);
  BEGIN
    v := REPLACE(TRANSLATE(LOWER(p_libelle), c_accents, c_lettres), 'œ', 'oe');
    v := TRIM(REGEXP_REPLACE(v, '[^a-z0-9]+', ' '));
    v := TRIM(REGEXP_REPLACE(v,
           '^(service|departement|unite|pole|laboratoire|centre|plateforme|secteur) ((de|du|des|d) )?((la|le|les|l) )?',
           '', 1, 1));
    RETURN v;
  END nettoyer_libelle;

  -- Enlève les numéros et lettres de fin (« psychatrie 2 » -> « psychatrie ») avant de comparer deux noms.
  FUNCTION racine_libelle(p_libelle IN VARCHAR2) RETURN VARCHAR2 DETERMINISTIC IS
  BEGIN
    RETURN REGEXP_REPLACE(p_libelle, '( ([0-9]+|[a-z]|[ivx]+))+$', '');
  END racine_libelle;

  -- Premier numéro cité, chiffres seuls, préfixe +33 ramené à 0.
  FUNCTION nettoyer_telephone(p_telephone IN VARCHAR2) RETURN VARCHAR2 DETERMINISTIC IS
    v VARCHAR2(4000);
  BEGIN
    v := REGEXP_REPLACE(REGEXP_SUBSTR(p_telephone, '^[^;/]+'), '[^0-9+]', '');
    v := REGEXP_REPLACE(v, '^(\+33|0033)0?', '0');
    RETURN CASE WHEN REGEXP_LIKE(v, '^0[0-9]{9}$') THEN v END;
  END nettoyer_telephone;

  -- UTL_MATCH renvoie un entier de 0 à 100.
  FUNCTION score_similarite(p_a IN VARCHAR2, p_b IN VARCHAR2) RETURN NUMBER DETERMINISTIC IS
  BEGIN
    RETURN CASE WHEN p_a IS NULL OR p_b IS NULL THEN 0 ELSE UTL_MATCH.JARO_WINKLER_SIMILARITY(p_a, p_b) END;
  END score_similarite;

END pkg_texte;
/
