"""Ponto de entrada da API.  Rode com:  uvicorn app.main:app --reload"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.database import engine
from app.routers import auth, playlists, stats, vitrine

DESCRIPTION = """
API do **álbuns**: cada pessoa guarda suas playlists, importa CSVs do Spotify
(Exportify) e consulta estatísticas da própria biblioteca.

Para testar aqui: crie uma conta em `POST /auth/register`, clique em **Authorize**
e entre com e-mail e senha.
"""

app = FastAPI(title="álbuns API", description=DESCRIPTION, version="2.0.0")
app.include_router(auth.router)
app.include_router(playlists.router)
app.include_router(stats.router)
app.include_router(vitrine.library)
app.include_router(vitrine.public)

WEB = Path(__file__).resolve().parent.parent / "web"
app.mount("/static", StaticFiles(directory=WEB / "static"), name="static")


@app.get("/", include_in_schema=False)
@app.get("/painel", include_in_schema=False)
@app.get("/v/{handle}", include_in_schema=False)
def pagina(handle: str | None = None) -> FileResponse:
    """A vitrine é uma página só; o JavaScript decide o que mostrar pelo endereço."""
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/health", tags=["Infra"])
def health() -> dict:
    """Verifica se a API está de pé e consegue falar com o banco."""
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok"}
