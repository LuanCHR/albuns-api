from __future__ import annotations

import io

import pytest
from sqlalchemy import select

from tests.conftest import TODAY, make_user

PLAYLIST_CSV = (
    "Track URI,Track Name,Artist URI(s),Artist Name(s),Album URI,Album Name,Album Image URL,"
    "Album Release Date,Track Duration (ms),Added At\n"
    "u1,Água de Março,a1,Elis Regina;Tom Jobim,al1,Elis & Tom,https://i.scdn.co/image/aaa,1974-01-01,175000,2024-01-02T10:00:00Z\n"
    "u2,Corcovado,a2,Tom Jobim,al2,Stone Flower,https://i.scdn.co/image/bbb,1970,180000,2024-01-03T10:00:00Z\n"
    "u3,Truque,a3,Alguém,al3,Sem Capa,javascript:alert(1),2020,200000,\n"
)
ALBUMS_CSV = (
    "Album URI,Album Name,Album Artist URI(s),Album Artist Name(s),Album Type,Album Release Date,"
    "Total Tracks,Album Image URL,Added At\n"
    "x1,Clube da Esquina,y1,Milton Nascimento,album,1972,21,https://i.scdn.co/image/ccc,2024-02-01T10:00:00Z\n"
)


def upload(client, auth, files):
    payload = [("files", (n, io.BytesIO(c.encode()), "text/csv")) for n, c in files]
    return client.post("/library/import", files=payload, headers=auth)


def set_handle(client, auth, handle="ana"):
    return client.patch("/auth/me", json={"handle": handle, "bio": "oi"}, headers=auth)


def test_import_lote_reconhece_playlist_e_albuns(client, auth):
    set_handle(client, auth)
    r = upload(client, auth, [("Minha_Playlist.csv", PLAYLIST_CSV), ("albuns.csv", ALBUMS_CSV)])
    assert r.status_code == 200
    kinds = {x["filename"]: x for x in r.json()["results"]}
    assert kinds["Minha_Playlist.csv"]["kind"] == "playlist"
    assert kinds["Minha_Playlist.csv"]["name"] == "Minha Playlist"
    assert kinds["Minha_Playlist.csv"]["imported"] == 3
    assert kinds["albuns.csv"]["kind"] == "albums"
    assert kinds["albuns.csv"]["imported"] == 1


def test_arquivo_ruim_nao_derruba_os_outros(client, auth):
    r = upload(client, auth, [("lixo.csv", "a,b\n1,2\n"), ("ok.csv", ALBUMS_CSV)])
    results = r.json()["results"]
    assert results[0]["kind"] == "erro" and results[0]["error"]
    assert results[1]["imported"] == 1


def test_reimportar_nao_duplica(client, auth):
    upload(client, auth, [("p.csv", PLAYLIST_CSV), ("a.csv", ALBUMS_CSV)])
    r = upload(client, auth, [("p.csv", PLAYLIST_CSV), ("a.csv", ALBUMS_CSV)])
    assert [x["imported"] for x in r.json()["results"]] == [0, 0]
    assert len(client.get("/playlists", headers=auth).json()) == 1
    assert len(client.get("/albums", headers=auth).json()) == 1


def test_vitrine_publica_sem_login(client, auth):
    set_handle(client, auth)
    upload(client, auth, [("Mix.csv", PLAYLIST_CSV), ("a.csv", ALBUMS_CSV)])
    r = client.get("/u/ana")  # sem cabeçalho de autenticação
    body = r.json()
    assert r.status_code == 200 and body["name"] == "Ana" and body["bio"] == "oi"
    assert body["playlists"][0]["covers"] == [
        "https://i.scdn.co/image/aaa",
        "https://i.scdn.co/image/bbb",
    ]
    assert body["albums"][0]["name"] == "Clube da Esquina"
    assert "email" not in r.text


def test_link_que_nao_e_https_nao_vira_imagem(client, auth):
    set_handle(client, auth)
    upload(client, auth, [("Mix.csv", PLAYLIST_CSV)])
    pid = client.get("/u/ana").json()["playlists"][0]["id"]
    tracks = client.get(f"/u/ana/playlists/{pid}").json()["tracks"]
    assert tracks[2]["image_url"] is None


def test_playlist_privada_some_da_vitrine(client, auth):
    set_handle(client, auth)
    upload(client, auth, [("Mix.csv", PLAYLIST_CSV)])
    pid = client.get("/u/ana").json()["playlists"][0]["id"]
    client.patch(f"/playlists/{pid}", json={"is_public": False}, headers=auth)
    assert client.get("/u/ana").json()["playlists"] == []
    assert client.get(f"/u/ana/playlists/{pid}").status_code == 404
    assert client.get(f"/playlists/{pid}", headers=auth).status_code == 200  # dona ainda vê


def test_playlist_de_outra_pessoa_nao_aparece_no_perfil_errado(client, auth, other_auth):
    set_handle(client, auth, "ana")
    set_handle(client, other_auth, "bia")
    upload(client, auth, [("Mix.csv", PLAYLIST_CSV)])
    pid = client.get("/u/ana").json()["playlists"][0]["id"]
    assert client.get(f"/u/bia/playlists/{pid}").status_code == 404


def test_perfil_inexistente_404(client):
    assert client.get("/u/ninguem").status_code == 404


def test_endereco_unico_e_validado(client, auth, other_auth):
    assert set_handle(client, auth, "ana").status_code == 200
    assert set_handle(client, other_auth, "ana").status_code == 409
    assert set_handle(client, other_auth, "@Bia").json()["handle"] == "bia"
    assert client.patch("/auth/me", json={"handle": "a b"}, headers=auth).status_code == 422
    assert client.patch("/auth/me", json={"handle": "ab"}, headers=auth).status_code == 422


PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def test_capa_propria(client, auth):
    set_handle(client, auth)
    upload(client, auth, [("Mix.csv", PLAYLIST_CSV)])
    pid = client.get("/u/ana").json()["playlists"][0]["id"]
    r = client.put(f"/playlists/{pid}/cover", files={"file": ("c.png", PNG, "image/png")}, headers=auth)
    assert r.status_code == 204
    cover = client.get(f"/u/ana/playlists/{pid}/cover")
    assert cover.status_code == 200 and cover.headers["content-type"] == "image/png"
    assert client.get("/u/ana").json()["playlists"][0]["has_cover"] is True
    client.delete(f"/playlists/{pid}/cover", headers=auth)
    assert client.get(f"/u/ana/playlists/{pid}/cover").status_code == 404


def test_capa_rejeita_arquivo_que_nao_e_imagem(client, auth):
    upload(client, auth, [("Mix.csv", PLAYLIST_CSV)])
    pid = client.get("/playlists", headers=auth).json()[0]["id"]
    # diz ser PNG, mas o conteúdo é HTML
    r = client.put(
        f"/playlists/{pid}/cover",
        files={"file": ("c.png", b"<script>alert(1)</script>", "image/png")},
        headers=auth,
    )
    assert r.status_code == 422


def test_capa_so_da_dona(client, auth, other_auth):
    upload(client, auth, [("Mix.csv", PLAYLIST_CSV)])
    pid = client.get("/playlists", headers=auth).json()[0]["id"]
    r = client.put(f"/playlists/{pid}/cover", files={"file": ("c.png", PNG, "image/png")}, headers=other_auth)
    assert r.status_code == 404


def test_remover_album_so_da_dona(client, auth, other_auth):
    upload(client, auth, [("a.csv", ALBUMS_CSV)])
    aid = client.get("/albums", headers=auth).json()[0]["id"]
    assert client.delete(f"/albums/{aid}", headers=other_auth).status_code == 404
    assert client.delete(f"/albums/{aid}", headers=auth).status_code == 204


def test_seed_tem_vitrine_demo(client, db):
    from app.seed import seed_demo
    from tests.conftest import TODAY

    seed_demo(db, today=TODAY)
    body = client.get("/u/demo").json()
    assert len(body["playlists"]) == 8 and len(body["albums"]) == 14


def test_paginas_html(client):
    for path in ("/", "/painel", "/v/demo"):
        r = client.get(path)
        assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert client.get("/static/logo.svg").status_code == 200


# ---- capa pelo link do Spotify ---------------------------------------------- #
def _playlist_id(client, auth):
    upload(client, auth, [("Mix.csv", PLAYLIST_CSV)])
    return client.get("/playlists", headers=auth).json()[0]["id"]


def test_capa_pelo_link_funciona(client, auth, monkeypatch):
    from app.services import spotify_cover

    monkeypatch.setattr(spotify_cover, "fetch_playlist_cover", lambda link: PNG)
    pid = _playlist_id(client, auth)
    r = client.post(f"/playlists/{pid}/cover/from-link", json={"url": "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M"}, headers=auth)
    assert r.status_code == 204
    assert client.get("/playlists", headers=auth).json()[0]["has_cover"] is True


def test_capa_pelo_link_sem_miniatura_avisa_e_nao_quebra(client, auth, monkeypatch):
    from app.services import spotify_cover

    def sem_capa(link):
        raise spotify_cover.CoverLookupError("O Spotify não informou a capa desta playlist.")

    monkeypatch.setattr(spotify_cover, "fetch_playlist_cover", sem_capa)
    pid = _playlist_id(client, auth)
    r = client.post(f"/playlists/{pid}/cover/from-link", json={"url": "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M"}, headers=auth)
    assert r.status_code == 422 and "Link salvo" in r.json()["detail"]
    pl = client.get("/playlists", headers=auth).json()[0]
    assert pl["has_cover"] is False
    assert pl["spotify_url"] == "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M"  # o link ficou


def test_capa_pelo_link_so_da_dona(client, auth, other_auth, monkeypatch):
    from app.services import spotify_cover

    monkeypatch.setattr(spotify_cover, "fetch_playlist_cover", lambda link: PNG)
    pid = _playlist_id(client, auth)
    r = client.post(f"/playlists/{pid}/cover/from-link", json={"url": "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M"}, headers=other_auth)
    assert r.status_code == 404


def test_link_invalido_e_recusado_sem_acessar_a_rede():
    import pytest

    from app.services import spotify_cover

    for bad in ("http://open.spotify.com/playlist/abcdefghij", "https://evil.com/playlist/abcdefghij",
                "https://open.spotify.com.evil.com/playlist/abcdefghij", "file:///etc/passwd", ""):
        with pytest.raises(spotify_cover.CoverLookupError):
            spotify_cover.fetch_playlist_cover(bad)


def test_imagem_so_de_dominio_do_spotify(monkeypatch):
    import json

    import pytest

    from app.services import spotify_cover

    def fake_get(url, limit):
        return json.dumps({"thumbnail_url": "https://evil.com/x.png"}).encode()

    monkeypatch.setattr(spotify_cover, "_get", fake_get)
    with pytest.raises(spotify_cover.CoverLookupError, match="não é do Spotify"):
        spotify_cover.fetch_playlist_cover("https://open.spotify.com/playlist/abcdefghij")


def test_oembed_sem_thumbnail(monkeypatch):
    import pytest

    from app.services import spotify_cover

    monkeypatch.setattr(spotify_cover, "_get", lambda url, limit: b'{"thumbnail_url": null}')
    with pytest.raises(spotify_cover.CoverLookupError, match="não informou"):
        spotify_cover.fetch_playlist_cover("https://open.spotify.com/playlist/abcdefghij")


def test_importacao_avisa_faixas_sem_capa(client, auth):
    sem_coluna = "Track Name,Artist Name(s),Track Duration (ms)\nA,B,200000\nC,D,210000\n"
    r = upload(client, auth, [("Sem_capa.csv", sem_coluna), ("Mix.csv", PLAYLIST_CSV)])
    por_nome = {x["filename"]: x for x in r.json()["results"]}
    assert por_nome["Sem_capa.csv"]["without_cover"] == 2
    assert por_nome["Mix.csv"]["without_cover"] == 1  # a linha com link inválido


# ---- foto de perfil ----------------------------------------------------------- #
def test_foto_de_perfil(client, auth):
    set_handle(client, auth)
    assert client.get("/u/ana").json()["has_avatar"] is False
    assert client.get("/u/ana/avatar").status_code == 404
    r = client.put("/auth/me/avatar", files={"file": ("a.png", PNG, "image/png")}, headers=auth)
    assert r.status_code == 204
    assert client.get("/u/ana").json()["has_avatar"] is True
    img = client.get("/u/ana/avatar")
    assert img.status_code == 200 and img.headers["content-type"] == "image/png"
    assert client.get("/auth/me", headers=auth).json()["has_avatar"] is True
    client.delete("/auth/me/avatar", headers=auth)
    assert client.get("/u/ana/avatar").status_code == 404


def test_foto_recusa_nao_imagem_e_arquivo_grande(client, auth):
    bad = client.put("/auth/me/avatar", files={"file": ("a.png", b"<html>", "image/png")}, headers=auth)
    assert bad.status_code == 422
    big = client.put("/auth/me/avatar", files={"file": ("a.png", PNG + b"0" * 600_000, "image/png")}, headers=auth)
    assert big.status_code == 413
    assert client.put("/auth/me/avatar", files={"file": ("a.png", PNG, "image/png")}).status_code == 401


# ---- capas que faltam (pelo URI do álbum) --------------------------------------- #
SEM_IMAGEM = (
    "Track Name,Artist Name(s),Album URI,Album Name,Track Duration (ms)\n"
    "A,B,spotify:album:4aawyAB9vmqN3uQ7FjRGTy,Disco 1,200000\n"
    "C,D,spotify:album:4aawyAB9vmqN3uQ7FjRGTy,Disco 1,210000\n"
    "E,F,spotify:album:0ETFjACtuP2ADo6LFhL6HN,Disco 2,220000\n"
    "G,H,lixo,Disco 3,230000\n"
)


def test_preencher_capas_pelo_album(client, auth, monkeypatch):
    from app.services import spotify_cover

    set_handle(client, auth)
    upload(client, auth, [("Mix.csv", SEM_IMAGEM)])

    def fake(uri):
        if uri.endswith("0ETFjACtuP2ADo6LFhL6HN"):
            raise spotify_cover.CoverLookupError("sem capa")
        return "https://i.scdn.co/image/capa-do-disco-1"

    monkeypatch.setattr(spotify_cover, "album_thumbnail_url", fake)
    r = client.post("/library/fill-covers", headers=auth).json()
    assert r == {"filled": 1, "failed": 1, "remaining": 0}
    pid = client.get("/playlists", headers=auth).json()[0]["id"]
    tracks = client.get(f"/u/ana/playlists/{pid}").json()["tracks"]
    assert [t["image_url"] for t in tracks] == ["https://i.scdn.co/image/capa-do-disco-1"] * 2 + [None, None]
    # segunda rodada não tenta de novo o que falhou
    assert client.post("/library/fill-covers", headers=auth).json() == {"filled": 0, "failed": 0, "remaining": 0}


def test_preencher_capas_exige_login(client):
    assert client.post("/library/fill-covers").status_code == 401


def test_album_uri_invalido_e_descartado():
    from app.schemas import TrackIn

    t = TrackIn(title="x", artist="y", duration_ms=1000, album_uri="spotify:album:../../etc")
    assert t.album_uri is None


# ---- exportação estática (GitHub Pages) ------------------------------------ #
def test_exportacao_estatica_so_leva_o_que_e_publico(db, engine, tmp_path, monkeypatch):
    import json

    from sqlalchemy.orm import sessionmaker

    from app import export_static
    from app.models import Playlist
    from app.seed import seed_demo

    user = seed_demo(db, today=TODAY)
    privada = db.scalars(select(Playlist).where(Playlist.owner_id == user.id)).first()
    privada.is_public = False
    comcapa = db.scalars(
        select(Playlist).where(Playlist.owner_id == user.id, Playlist.is_public.is_(True))
    ).first()
    comcapa.cover_data, comcapa.cover_type = PNG, "image/png"
    user.avatar_data, user.avatar_type = PNG, "image/png"
    db.commit()
    monkeypatch.setattr(export_static, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False))

    out = tmp_path / "site"
    stats = export_static.export("demo", out)

    data = json.loads((out / "data" / "showcase.json").read_text(encoding="utf-8"))
    ids = {p["id"] for p in data["playlists"]}
    assert privada.id not in ids and stats["playlists"] == len(ids)
    assert not (out / "data" / "playlists" / f"{privada.id}.json").exists()
    assert data["avatar_url"].startswith("media/avatar.")
    assert (out / data["avatar_url"]).read_bytes() == PNG
    cover = next(p for p in data["playlists"] if p["id"] == comcapa.id)
    assert (out / cover["cover_url"]).read_bytes() == PNG
    for pid in ids:
        assert (out / "data" / "playlists" / f"{pid}.json").exists()

    # nada de e-mail ou senha em nenhum arquivo de dados
    texto = " ".join(f.read_text(encoding="utf-8") for f in (out / "data").rglob("*.json"))
    assert user.email not in texto and "password" not in texto and "hashed" not in texto

    html = (out / "index.html").read_text(encoding="utf-8")
    assert 'href="/' not in html and 'src="/static' not in html  # caminhos relativos
    assert '"handle": "demo"' in (out / "static" / "config.js").read_text(encoding="utf-8")


def test_exportacao_recusa_pasta_alheia_e_handle_inexistente(db, engine, tmp_path, monkeypatch):
    from sqlalchemy.orm import sessionmaker

    from app import export_static
    from app.seed import seed_demo

    seed_demo(db, today=TODAY)
    monkeypatch.setattr(export_static, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False))

    alheia = tmp_path / "documentos"
    alheia.mkdir()
    (alheia / "importante.txt").write_text("não apague")
    with pytest.raises(SystemExit):
        export_static.export("demo", alheia)
    assert (alheia / "importante.txt").exists()

    with pytest.raises(SystemExit):
        export_static.export("ninguem", tmp_path / "site")
