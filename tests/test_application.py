import pytest
from conftest import RACINE

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402


@pytest.fixture(scope="module")
def page():
    return AppTest.from_file(str(RACINE / "app" / "application.py"), default_timeout=90).run()


def test_chaque_document_s_affiche(page):
    documents = page.selectbox[0]
    for d in documents.options:
        documents.select(d).run()
        assert not page.exception, d


def test_un_nom_saisi_est_rapproche(page):
    page.text_input[0].set_value("Service de psychatrie 2").run()
    assert not page.exception


def test_chaque_question_a_une_reponse(page):
    questions = page.selectbox[1]
    for q in questions.options:
        questions.select(q).run()
        assert not page.exception, q
