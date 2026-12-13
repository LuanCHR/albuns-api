import pytest

from app.services import importer

CSV = (
    "Track URI,Track Name,Album Name,Artist Name(s),Release Date,Duration (ms),Added At\n"
    'spotify:track:1,Estrada de Cobre,Rotas,Maré Azul;Convidado,1994-05-10,215000,2025-01-03T10:00:00Z\n'
    "spotify:track:2,Janela Lenta,Quintal,Rio em Chamas,2011,180000,2025-02-01T09:30:00Z\n"
    "spotify:track:3,Sem Duração,Quintal,Rio em Chamas,2011,,2025-02-01T09:30:00Z\n"
    "spotify:track:4,,Quintal,Rio em Chamas,2011,180000,2025-02-01T09:30:00Z\n"
)


def upload(client, auth, content=CSV, filename="Madrugada.csv", query=""):
    data = content if isinstance(content, bytes) else content.encode("utf-8-sig")
    return client.post(
        f"/playlists/import{query}",
        files={"file": (filename, data, "text/csv")},
        headers=auth,
    )


def test_parser_le_o_formato_do_exportify():
    tracks, skipped = importer.parse_playlist_csv(CSV.encode())
    assert [t.title for t in tracks] == ["Estrada de Cobre", "Janela Lenta"]
    assert tracks[0].artist == "Maré Azul"  # só o primeiro artista
    assert tracks[0].release_year == 1994 and tracks[1].release_year == 2011
    assert tracks[0].added_at.year == 2025 and tracks[0].added_at.tzinfo is None
    assert skipped == 2  # sem duração e sem título


def test_parser_aceita_cabecalho_em_outra_caixa_e_ordem():
    csv = "ARTIST,TITLE,DURATION_MS\nMaré Azul,Eco Quieta,200000\n"
    tracks, skipped = importer.parse_playlist_csv(csv.encode())
    assert len(tracks) == 1 and skipped == 0 and tracks[0].album == ""


def test_parser_rejeita_arquivo_sem_colunas_obrigatorias():
    with pytest.raises(importer.ImportFormatError, match="artista"):
        importer.parse_playlist_csv(b"Track Name,Album\nx,y\n")
    with pytest.raises(importer.ImportFormatError):
        importer.parse_playlist_csv(b"")


def test_parser_rejeita_arquivo_fora_de_utf8():
    with pytest.raises(importer.ImportFormatError, match="UTF-8"):
        importer.parse_playlist_csv("Track Name,Artist\nÁ,B\n".encode("latin-1"))


def test_importar_cria_playlist_com_o_nome_do_arquivo(client, auth):
    response = upload(client, auth)
    assert response.status_code == 201
    body = response.json()
    assert body["playlist"]["name"] == "Madrugada"
    assert body["imported"] == 2 and body["skipped"] == 2
    assert body["playlist"]["track_count"] == 2


def test_importar_com_nome_escolhido(client, auth):
    response = upload(client, auth, query="?name=Minha%20lista")
    assert response.json()["playlist"]["name"] == "Minha lista"


def test_importar_nome_repetido_da_conflito_e_nao_deixa_lixo(client, auth):
    assert upload(client, auth).status_code == 201
    assert upload(client, auth).status_code == 409
    assert len(client.get("/playlists", headers=auth).json()) == 1


def test_importar_conta_duplicatas_dentro_do_arquivo_como_ignoradas(client, auth):
    linha = "x,Eco Quieta,Rotas,Maré Azul,2000,200000,2025-01-01T00:00:00Z\n"
    csv = "Track URI,Track Name,Album Name,Artist Name(s),Release Date,Duration (ms),Added At\n" + linha * 3
    body = upload(client, auth, csv).json()
    assert body["imported"] == 1 and body["skipped"] == 2


def test_importar_arquivo_invalido_e_grande_demais(client, auth):
    assert upload(client, auth, "a,b\n1,2\n").status_code == 422
    assert upload(client, auth, b"x" * (2 * 1024 * 1024 + 1)).status_code == 413
    assert client.get("/playlists", headers=auth).json() == []


def test_importar_exige_login(client):
    response = client.post("/playlists/import", files={"file": ("a.csv", b"x", "text/csv")})
    assert response.status_code == 401
