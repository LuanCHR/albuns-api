from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import main, models  # noqa: F401  (registra as tabelas)
from app.database import Base, get_db

TODAY = date(2026, 12, 7)


@pytest.fixture
def engine():
    # Uma única conexão compartilhada: o banco em memória some quando ela fecha.
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, _record):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine):
    with Session(engine) as session:
        yield session


@pytest.fixture
def client(engine, monkeypatch):
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override():
        with factory() as session:
            yield session

    main.app.dependency_overrides[get_db] = override
    monkeypatch.setattr(main, "engine", engine)
    with TestClient(main.app) as test_client:
        yield test_client
    main.app.dependency_overrides.clear()


def make_user(client: TestClient, email: str = "ana@example.com", password: str = "senha-forte-1"):
    """Cadastra, entra e devolve os cabeçalhos de autenticação."""
    client.post("/auth/register", json={"email": email, "name": "Ana", "password": password})
    token = client.post("/auth/login", data={"username": email, "password": password}).json()[
        "access_token"
    ]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth(client):
    return make_user(client)


@pytest.fixture
def other_auth(client):
    return make_user(client, "bia@example.com")


@pytest.fixture
def track_payload():
    return {
        "title": "Estrada de Cobre",
        "artist": "Maré Azul",
        "album": "Última Estação",
        "release_year": 1994,
        "duration_ms": 215000,
    }
