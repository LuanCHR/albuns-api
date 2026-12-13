from tests.conftest import make_user


def register(client, **overrides):
    body = {"email": "ana@example.com", "name": "Ana", "password": "senha-forte-1", **overrides}
    return client.post("/auth/register", json=body)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_cadastro_nao_devolve_senha(client):
    response = register(client)
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "ana@example.com"
    assert "password" not in body and "password_hash" not in body


def test_email_duplicado_mesmo_com_maiusculas(client):
    register(client)
    assert register(client, email="ANA@Example.com").status_code == 409


def test_validacoes_do_cadastro(client):
    assert register(client, email="sem-arroba").status_code == 422
    assert register(client, password="curta").status_code == 422
    assert register(client, name="").status_code == 422


def test_login_correto_e_incorreto(client):
    register(client)
    ok = client.post("/auth/login", data={"username": "Ana@example.com", "password": "senha-forte-1"})
    assert ok.status_code == 200 and ok.json()["token_type"] == "bearer"
    wrong = client.post("/auth/login", data={"username": "ana@example.com", "password": "errada!!"})
    assert wrong.status_code == 401
    unknown = client.post("/auth/login", data={"username": "x@example.com", "password": "senha-forte-1"})
    assert unknown.status_code == 401
    assert wrong.json() == unknown.json()  # não revela se o e-mail existe


def test_me_exige_token(client):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer lixo"}).status_code == 401
    headers = make_user(client)
    assert client.get("/auth/me", headers=headers).json()["email"] == "ana@example.com"
