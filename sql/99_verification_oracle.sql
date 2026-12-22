-- À lancer dans Oracle après 01, 02 et 03 : vérifie que les fonctions PL/SQL et les déclencheurs donnent bien
-- les mêmes réponses que les fonctions Python de la démonstration. Le script n'enregistre rien (ROLLBACK).
-- Résultat attendu, avec SET SERVEROUTPUT ON : « Toutes les vérifications sont passées ».

DECLARE
  v_erreurs  PLS_INTEGER := 0;
  v_nom      VARCHAR2(300);
  v_tel      VARCHAR2(20);
  v_mail     VARCHAR2(120);

  PROCEDURE verifier(p_cas IN VARCHAR2, p_obtenu IN VARCHAR2, p_attendu IN VARCHAR2) IS
  BEGIN
    IF p_obtenu = p_attendu OR (p_obtenu IS NULL AND p_attendu IS NULL) THEN
      RETURN;
    END IF;
    v_erreurs := v_erreurs + 1;
    DBMS_OUTPUT.PUT_LINE('ÉCHEC ' || p_cas || ' : obtenu « ' || p_obtenu || ' », attendu « ' || p_attendu || ' »');
  END verifier;
BEGIN
  verifier('nettoyage 1', pkg_texte.nettoyer_libelle('  Service de Cardiologie  Sud '), 'cardiologie sud');
  verifier('nettoyage 2', pkg_texte.nettoyer_libelle('Département d''Hématologie'), 'hematologie');
  verifier('nettoyage 3', pkg_texte.nettoyer_libelle('Gynécologie - Obstétrique'), 'gynecologie obstetrique');
  verifier('nettoyage 4', pkg_texte.nettoyer_libelle('Unité des soins palliatifs'), 'soins palliatifs');
  verifier('nettoyage 5', pkg_texte.nettoyer_libelle('Cœur et vaisseaux'), 'coeur et vaisseaux');
  verifier('nettoyage 6', pkg_texte.nettoyer_libelle(NULL), NULL);
  verifier('racine 1', pkg_texte.racine_libelle('psychatrie 2'), 'psychatrie');
  verifier('racine 2', pkg_texte.racine_libelle('chirurgie a iii'), 'chirurgie');
  verifier('racine 3', pkg_texte.racine_libelle('cardiologie nord'), 'cardiologie nord');
  verifier('téléphone 1', pkg_texte.nettoyer_telephone('+33 (0)1 99 00 12 34'), '0199001234');
  verifier('téléphone 2', pkg_texte.nettoyer_telephone('01.99.00.12.34 / 01 99 00 56 78'), '0199001234');
  verifier('téléphone 3', pkg_texte.nettoyer_telephone('non communiqué'), NULL);
  verifier('similarité 1', TO_CHAR(pkg_texte.score_similarite('radiologie', 'cardiologie')), '94');
  verifier('similarité 2', TO_CHAR(pkg_texte.score_similarite('psychatrie', 'psychiatrie')), '94');
  verifier('similarité 3', TO_CHAR(pkg_texte.score_similarite('thanatologie', 'traumatologie')), '88');
  verifier('similarité 4', TO_CHAR(pkg_texte.score_similarite('urgences', 'urgences')), '100');
  verifier('similarité 5', TO_CHAR(pkg_texte.score_similarite(NULL, 'urgences')), '0');

  -- le déclencheur nettoie une insertion faite à la main
  INSERT INTO commune (code_postal, ville, region) VALUES ('99999', 'Ville de test', 'Région de test');
  INSERT INTO hopital (id_hopital, nom_nettoye, nom, code_postal, telephone, email)
  VALUES (-1, 'x', '  Hôpital de Test ', '99999', '+33 1 99 00 12 34', ' Contact@Example.org ');
  SELECT nom_nettoye, telephone, email INTO v_nom, v_tel, v_mail FROM hopital WHERE id_hopital = -1;
  verifier('déclencheur, nom', v_nom, 'hopital de test');
  verifier('déclencheur, téléphone', v_tel, '0199001234');
  verifier('déclencheur, courriel', v_mail, 'contact@example.org');
  ROLLBACK;

  IF v_erreurs > 0 THEN
    RAISE_APPLICATION_ERROR(-20001, v_erreurs || ' vérification(s) en échec');
  END IF;
  DBMS_OUTPUT.PUT_LINE('Toutes les vérifications sont passées');
END;
/
