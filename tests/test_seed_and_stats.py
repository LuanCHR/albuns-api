from datetime import date

from sqlalchemy import func, select

from app import models
from app.seed import DEMO_EMAIL, DEMO_PASSWORD, seed_demo
from tests.conftest import TODAY, make_user


def test_seed_cria_conta_e_biblioteca(db):
    user = seed_demo(db, today=TODAY)
    assert user.email == DEMO_EMAIL
    assert db.scalar(select(func.count()).select_from(models.Playlist)) == 8
    assert db.scalar(select(func.count()).select_from(models.Track)) > 100


def test_seed_e_deterministico_e_idempotente(engine):
    from sqlalchemy.orm import Session

    def snapshot():
        with Session(engine) as s:
            return s.execute(
                select(models.Track.title, models.Track.release_year).order_by(models.Track.id)
            ).all()

    with Session(engine) as s:
        seed_demo(s, today=TODAY)
    first = snapshot()
    with Session(engine) as s:
        seed_demo(s, today=TODAY)  # segunda chamada não duplica
    assert snapshot() == first


def test_seed_nao_gera_datas_no_futuro(db):
    seed_demo(db, today=date(2026, 12, 7))
    latest = db.scalar(select(func.max(models.PlaylistTrack.added_at)))
    assert latest.date() <= date(2026, 12, 7)


def test_login_da_conta_de_exemplo(client, db):
    seed_demo(db, today=TODAY)
    response = client.post("/auth/login", data={"username": DEMO_EMAIL, "password": DEMO_PASSWORD})
    assert response.status_code == 200


def login_demo(client):
    token = client.post(
        "/auth/login", data={"username": DEMO_EMAIL, "password": DEMO_PASSWORD}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_rotas_de_estatisticas_com_dados(client, db):
    seed_demo(db, today=TODAY)
    auth = login_demo(client)

    overview = client.get("/stats/overview", headers=auth).json()
    assert overview["playlists"] == 8 and overview["tracks"] > 100
    assert 0 < overview["top5_artists_share"] <= 100

    decades = client.get("/stats/decades", headers=auth).json()
    assert sum(d["tracks"] for d in decades) <= overview["tracks"]

    top = client.get("/stats/top-artists?limit=3", headers=auth).json()
    assert len(top) == 3 and top[0]["tracks"] >= top[1]["tracks"] >= top[2]["tracks"]

    months = client.get("/stats/additions", headers=auth).json()
    assert months[-1]["cumulative"] == sum(m["added"] for m in months)

    assert len(client.get("/stats/overlaps?limit=2", headers=auth).json()) == 2
    assert client.get("/stats/top-artists?limit=0", headers=auth).status_code == 422


def test_estatisticas_ficam_isoladas_por_usuario(client, db):
    seed_demo(db, today=TODAY)
    novo = make_user(client, "novo@example.com")
    overview = client.get("/stats/overview", headers=novo).json()
    assert overview["tracks"] == 0 and overview["median_year"] is None
    assert overview["top5_artists_share"] is None
    for path in ("decades", "top-artists", "additions", "overlaps"):
        assert client.get(f"/stats/{path}", headers=novo).json() == []


def test_frame_from_csvs_junta_playlists_e_reaproveita_ids():
    from app.services.library import frame_from_csvs

    cabecalho = "Track Name,Album Name,Artist Name(s),Release Date,Duration (ms),Added At\n"
    a = cabecalho + "Eco,Rotas,Maré Azul,1994,200000,2025-01-01T00:00:00Z\nJanela,Rotas,Maré Azul,1994,180000,2025-01-02T00:00:00Z\n"
    b = cabecalho + "Eco,Rotas,Maré Azul,1994,200000,2025-03-01T00:00:00Z\nEco,Rotas,Maré Azul,1994,200000,2025-03-02T00:00:00Z\n"
    df, errors = frame_from_csvs([("A.csv", a.encode()), ("B.csv", b.encode()), ("ruim.csv", b"x,y\n1,2\n")])
    assert len(errors) == 1 and errors[0].startswith("ruim.csv")
    assert sorted(df["playlist"].unique()) == ["A", "B"]
    assert df["track_id"].nunique() == 2  # "Eco" é a mesma faixa nas duas playlists
    assert len(df) == 3  # a linha repetida dentro de B conta uma vez


def test_seed_e_igual_entre_processos_com_hash_diferente():
    """Regressão: um set de strings na semente deixava a biblioteca diferente a cada execução."""
    import os
    import subprocess
    import sys

    code = (
        "from datetime import date\n"
        "from sqlalchemy import select\n"
        "from sqlalchemy.orm import Session\n"
        "from app.database import Base, make_engine\n"
        "from app import models\n"
        "from app.seed import seed_demo\n"
        "e = make_engine('sqlite:///:memory:'); Base.metadata.create_all(e)\n"
        "with Session(e) as s:\n"
        "    seed_demo(s, today=date(2026, 12, 7))\n"
        "    print(sorted(s.execute(select(models.Track.title)).scalars().all()))\n"
    )
    outputs = set()
    for hash_seed in ("1", "2", "3"):
        env = {**os.environ, "PYTHONHASHSEED": hash_seed}
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, check=True)
        outputs.add(result.stdout)
    assert len(outputs) == 1
