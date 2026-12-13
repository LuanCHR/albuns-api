"""Estatísticas da biblioteca do usuário logado."""

from __future__ import annotations

from typing import Annotated

import pandas as pd
from fastapi import APIRouter, Query

from analysis import metrics
from app.deps import CurrentUser, DbSession
from app.services.library import library_df

router = APIRouter(prefix="/stats", tags=["Estatísticas"])


def _records(df: pd.DataFrame) -> list[dict]:
    """DataFrame -> lista de dicionários JSON-seguros (NaN/NA viram null)."""
    clean = df.astype(object).where(df.notna(), None)
    return clean.to_dict("records")


@router.get("/overview")
def overview(db: DbSession, user: CurrentUser) -> dict:
    """Totais: playlists, faixas únicas, artistas, horas e ano mediano."""
    df = library_df(db, user.id)
    return {**metrics.overview(df), "top5_artists_share": metrics.artist_concentration(df, 5)}


@router.get("/decades")
def decades(db: DbSession, user: CurrentUser) -> list[dict]:
    return _records(metrics.by_decade(library_df(db, user.id)))


@router.get("/top-artists")
def top_artists(
    db: DbSession, user: CurrentUser, limit: Annotated[int, Query(ge=1, le=50)] = 10
) -> list[dict]:
    return _records(metrics.top_artists(library_df(db, user.id), limit))


@router.get("/additions")
def additions(db: DbSession, user: CurrentUser) -> list[dict]:
    return _records(metrics.additions_by_month(library_df(db, user.id)))


@router.get("/overlaps")
def overlaps(
    db: DbSession, user: CurrentUser, limit: Annotated[int, Query(ge=1, le=50)] = 5
) -> list[dict]:
    """Pares de playlists com mais faixas em comum."""
    return _records(metrics.top_overlaps(library_df(db, user.id), limit))
