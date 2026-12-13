from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "dashboard" / "app.py")


def test_painel_abre_com_a_conta_de_exemplo_sem_erros():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    html = " ".join(m.value for m in at.markdown)
    for label in ("Faixas únicas", "Artistas", "Horas de música", "Ano mediano"):
        assert label in html
    assert len(at.dataframe) == 2  # pares parecidos e resumo das playlists
