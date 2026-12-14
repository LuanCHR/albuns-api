from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "dashboard" / "app.py")


def test_painel_abre_com_a_conta_de_exemplo_sem_erros():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    html = " ".join(m.value for m in at.markdown)
    assert "álbuns" in html  # o logo (alt) está no cabeçalho
    for trecho in ("faixas de", "artistas", "horas de música", "Playlists parecidas", "Quando entrou"):
        assert trecho in html
    assert "Dados fictícios" in html
