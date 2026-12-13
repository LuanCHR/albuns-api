"""Configuração da aplicação, lida de variáveis de ambiente (ou de um arquivo .env)."""

from __future__ import annotations

from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_SECRET = "chave-de-desenvolvimento-nao-use-em-producao"


class Settings(BaseSettings):
    # SQLite por padrão (zero configuração). Em produção, aponte para o PostgreSQL:
    #   DATABASE_URL=postgresql+psycopg://usuario:senha@host:5432/albuns
    database_url: str = "sqlite:///./data/albuns.db"
    secret_key: str = DEFAULT_SECRET
    access_token_minutes: int = 60

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def _require_real_secret_outside_sqlite(self) -> "Settings":
        """Com banco de verdade (produção), a chave padrão é um furo de segurança."""
        if not self.database_url.startswith("sqlite") and self.secret_key == DEFAULT_SECRET:
            raise ValueError("Defina SECRET_KEY: a chave padrão só serve para desenvolvimento.")
        if len(self.secret_key) < 32:
            raise ValueError("SECRET_KEY precisa ter pelo menos 32 caracteres.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
