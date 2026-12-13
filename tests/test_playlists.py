def create(client, auth, name="Madrugada", **extra):
    return client.post("/playlists", json={"name": name, **extra}, headers=auth)


def test_rotas_exigem_login(client):
    assert client.get("/playlists").status_code == 401
    assert client.post("/playlists", json={"name": "x"}).status_code == 401
    assert client.get("/stats/overview").status_code == 401


def test_criar_listar_e_detalhar(client, auth, track_payload):
    pid = create(client, auth, genre="Indie").json()["id"]
    client.post(f"/playlists/{pid}/tracks", json=track_payload, headers=auth)

    listing = client.get("/playlists", headers=auth).json()
    assert [p["name"] for p in listing] == ["Madrugada"]
    assert listing[0]["track_count"] == 1
    assert listing[0]["total_minutes"] == 3.6

    detail = client.get(f"/playlists/{pid}", headers=auth).json()
    assert detail["genre"] == "Indie"
    assert detail["tracks"][0]["artist"] == "Maré Azul"
    assert detail["tracks"][0]["position"] == 0


def test_nome_repetido_so_para_o_mesmo_dono(client, auth, other_auth):
    assert create(client, auth).status_code == 201
    assert create(client, auth).status_code == 409
    assert create(client, other_auth).status_code == 201


def test_validacao_da_playlist(client, auth):
    assert create(client, auth, name="").status_code == 422
    assert create(client, auth, name="x" * 121).status_code == 422


def test_atualizar_parcialmente(client, auth):
    pid = create(client, auth, genre="Rock").json()["id"]
    response = client.patch(f"/playlists/{pid}", json={"name": "Estrada"}, headers=auth)
    assert response.json()["name"] == "Estrada"
    assert response.json()["genre"] == "Rock"  # o que não foi enviado não muda
    cleared = client.patch(f"/playlists/{pid}", json={"genre": None}, headers=auth)
    assert cleared.json()["genre"] is None


def test_renomear_para_nome_existente_da_conflito(client, auth):
    create(client, auth, name="A")
    pid = create(client, auth, name="B").json()["id"]
    assert client.patch(f"/playlists/{pid}", json={"name": "A"}, headers=auth).status_code == 409


def test_apagar_playlist_mantem_as_faixas_no_catalogo(client, auth, track_payload, engine):
    from sqlalchemy import text

    pid = create(client, auth).json()["id"]
    client.post(f"/playlists/{pid}/tracks", json=track_payload, headers=auth)
    assert client.delete(f"/playlists/{pid}", headers=auth).status_code == 204
    assert client.get(f"/playlists/{pid}", headers=auth).status_code == 404
    with engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM tracks")).scalar() == 1
        assert conn.execute(text("SELECT COUNT(*) FROM playlist_tracks")).scalar() == 0


def test_playlist_de_outra_pessoa_responde_404(client, auth, other_auth, track_payload):
    pid = create(client, auth).json()["id"]
    assert client.get(f"/playlists/{pid}", headers=other_auth).status_code == 404
    assert client.patch(f"/playlists/{pid}", json={"name": "x"}, headers=other_auth).status_code == 404
    assert client.delete(f"/playlists/{pid}", headers=other_auth).status_code == 404
    assert client.post(f"/playlists/{pid}/tracks", json=track_payload, headers=other_auth).status_code == 404
    assert client.get("/playlists", headers=other_auth).json() == []


def test_faixa_repetida_na_playlist_da_conflito(client, auth, track_payload):
    pid = create(client, auth).json()["id"]
    assert client.post(f"/playlists/{pid}/tracks", json=track_payload, headers=auth).status_code == 201
    # acentos e a mesma faixa: tem que dar 409, nunca 500
    assert client.post(f"/playlists/{pid}/tracks", json=track_payload, headers=auth).status_code == 409
    assert len(client.get(f"/playlists/{pid}", headers=auth).json()["tracks"]) == 1


def test_mesma_faixa_em_duas_playlists_reaproveita_o_catalogo(client, auth, track_payload, engine):
    from sqlalchemy import text

    a = create(client, auth, name="A").json()["id"]
    b = create(client, auth, name="B").json()["id"]
    client.post(f"/playlists/{a}/tracks", json=track_payload, headers=auth)
    client.post(f"/playlists/{b}/tracks", json=track_payload, headers=auth)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM tracks")).scalar() == 1
        assert conn.execute(text("SELECT COUNT(*) FROM artists")).scalar() == 1


def test_validacao_da_faixa(client, auth, track_payload):
    pid = create(client, auth).json()["id"]
    for change in ({"duration_ms": 0}, {"release_year": 1800}, {"title": ""}, {"artist": ""}):
        response = client.post(
            f"/playlists/{pid}/tracks", json={**track_payload, **change}, headers=auth
        )
        assert response.status_code == 422, change


def test_posicao_cresce_e_remover_faixa(client, auth, track_payload):
    pid = create(client, auth).json()["id"]
    client.post(f"/playlists/{pid}/tracks", json=track_payload, headers=auth)
    second = client.post(
        f"/playlists/{pid}/tracks", json={**track_payload, "title": "Janela Lenta"}, headers=auth
    ).json()
    assert [t["position"] for t in second["tracks"]] == [0, 1]

    track_id = second["tracks"][0]["id"]
    assert client.delete(f"/playlists/{pid}/tracks/{track_id}", headers=auth).status_code == 204
    assert client.delete(f"/playlists/{pid}/tracks/{track_id}", headers=auth).status_code == 404
    assert len(client.get(f"/playlists/{pid}", headers=auth).json()["tracks"]) == 1


def test_paginacao(client, auth):
    for i in range(5):
        create(client, auth, name=f"P{i}")
    assert len(client.get("/playlists?limit=2", headers=auth).json()) == 2
    assert len(client.get("/playlists?limit=2&offset=4", headers=auth).json()) == 1
    assert client.get("/playlists?limit=0", headers=auth).status_code == 422
    assert client.get("/playlists?limit=101", headers=auth).status_code == 422
