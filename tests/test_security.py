import jwt

from app import security
from app.config import get_settings


def test_hash_nao_guarda_a_senha_e_valida():
    stored = security.hash_password("segredo-123")
    assert "segredo-123" not in stored
    assert security.verify_password("segredo-123", stored)
    assert not security.verify_password("outra-senha", stored)


def test_hash_usa_sal_diferente_a_cada_vez():
    assert security.hash_password("igual") != security.hash_password("igual")


def test_hash_malformado_nao_estoura():
    for bad in ("", "abc", "scrypt$1$2", "md5$1$2$3$ab$cd", "scrypt$x$y$z$zz$zz"):
        assert security.verify_password("qualquer", bad) is False


def test_token_ida_e_volta():
    assert security.decode_access_token(security.create_access_token(42)) == 42


def test_token_adulterado_ou_expirado_e_rejeitado():
    token = security.create_access_token(1)
    assert security.decode_access_token(token + "x") is None
    assert security.decode_access_token("lixo") is None
    expired = jwt.encode(
        {"sub": "1", "exp": 1}, get_settings().secret_key, algorithm=security.ALGORITHM
    )
    assert security.decode_access_token(expired) is None
    outra_chave = jwt.encode({"sub": "1"}, "chave-errada-com-32-bytes-no-minimo!!", algorithm="HS256")
    assert security.decode_access_token(outra_chave) is None


def test_chave_padrao_e_recusada_com_banco_de_producao():
    import pytest
    from pydantic import ValidationError

    from app.config import DEFAULT_SECRET, Settings

    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(database_url="postgresql+psycopg://u:p@h/db", secret_key=DEFAULT_SECRET)
    with pytest.raises(ValidationError, match="32"):
        Settings(secret_key="curta")
    assert Settings(database_url="postgresql+psycopg://u:p@h/db", secret_key="x" * 40)
