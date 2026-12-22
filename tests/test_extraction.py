from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import threading

import pytest

from entrepot_hospitalier.extraction import CONSIGNE, appeler_modele, controler

DOCUMENT = "Hôpital du Test\nCardiologie : 24 lits\nPavillon 12\nUrgences\n"


def reponse(*services, **etablissement):
    return json.dumps({"etablissement": {"nom": "Hôpital du Test", "citation": "Hôpital du Test", **etablissement},
                       "services": [{"libelle": l, "capacite": c, "citation": cit} for l, c, cit in services]})


def regles(anomalies):
    return [a[0] for a in anomalies]


def test_une_reponse_prouvee_passe_sans_changement():
    e, anomalies = controler(reponse(("Cardiologie", 24, "Cardiologie : 24 lits"), ("Urgences", None, "Urgences")), DOCUMENT)
    assert [(s.libelle, s.capacite) for s in e.services] == [("Cardiologie", 24), ("Urgences", None)]
    assert anomalies == []


def test_un_service_invente_est_ecarte():
    e, anomalies = controler(reponse(("Urologie", 10, "Le service Urologie dispose de 10 lits")), DOCUMENT)
    assert e.services == [] and regles(anomalies) == ["CITATION_ABSENTE"]


def test_un_nombre_invente_est_efface_mais_le_service_reste():
    e, anomalies = controler(reponse(("Urgences", 30, "Urgences")), DOCUMENT)
    assert e.services[0].capacite is None and regles(anomalies) == ["CAPACITE_NON_CITEE"]


def test_le_numero_du_service_ne_prouve_pas_une_capacite():
    e, anomalies = controler(reponse(("Pavillon 12", 12, "Pavillon 12")), DOCUMENT)
    assert e.services[0].capacite is None and regles(anomalies) == ["CAPACITE_NON_CITEE"]


def test_une_citation_qui_parle_d_un_autre_service_est_refusee():
    e, anomalies = controler(reponse(("Urgences", 24, "Cardiologie : 24 lits")), DOCUMENT)
    assert e.services == [] and regles(anomalies) == ["CITATION_ABSENTE"]


@pytest.mark.parametrize("brut, regle", [
    ('{"etablissement": {"nom"', "JSON_INVALIDE"), ('{"services": []}', "SCHEMA_INVALIDE"),
    (reponse(nom="Autre hôpital"), "ETABLISSEMENT_ABSENT")])
def test_un_document_illisible_est_rejete_en_entier(brut, regle):
    e, anomalies = controler(brut, DOCUMENT)
    assert e is None and regles(anomalies) == [regle]


def test_appel_d_une_api_compatible_openai():
    """Un faux serveur local : on vérifie la requête envoyée et la lecture de la réponse. Aucun modèle n'est appelé."""
    recu = {}

    class Serveur(BaseHTTPRequestHandler):
        def do_POST(self):
            recu.update(chemin=self.path, cle=self.headers.get("Authorization"), corps=json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            corps = json.dumps({"choices": [{"message": {"content": reponse(("Urgences", None, "Urgences"))}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            self.wfile.write(corps)

        def log_message(self, *_):
            pass

    serveur = HTTPServer(("127.0.0.1", 0), Serveur)
    threading.Thread(target=serveur.handle_request, daemon=True).start()
    brut = appeler_modele(DOCUMENT, f"http://127.0.0.1:{serveur.server_port}/v1", "modele-test", "cle-test")
    serveur.server_close()
    assert controler(brut, DOCUMENT)[0].services[0].libelle == "Urgences"
    assert recu["chemin"] == "/v1/chat/completions" and recu["cle"] == "Bearer cle-test"
    assert recu["corps"]["messages"][0]["content"] == CONSIGNE and DOCUMENT in recu["corps"]["messages"][1]["content"]
    assert recu["corps"]["temperature"] == 0 and recu["corps"]["response_format"]["type"] == "json_schema"


def test_sans_modele_le_message_dit_quoi_faire(monkeypatch):
    monkeypatch.delenv("LLM_MODELE", raising=False)
    with pytest.raises(SystemExit, match="LLM_MODELE"):
        appeler_modele(DOCUMENT)
