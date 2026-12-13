"""Carrega a biblioteca de um usuário como DataFrame para a análise."""

from __future__ import annotations

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Artist, Playlist, PlaylistTrack, Track

COLUMNS = ["playlist", "track_id", "title", "artist", "album", "year", "duration_min", "added_at"]


def library_df(db: Session, owner_id: int) -> pd.DataFrame:
    """Uma linha por faixa em cada playlist do usuário."""
    rows = db.execute(
        select(
            Playlist.name,
            Track.id,
            Track.title,
            Artist.name,
            Track.album,
            Track.release_year,
            Track.duration_ms,
            PlaylistTrack.added_at,
        )
        .select_from(PlaylistTrack)
        .join(Playlist, Playlist.id == PlaylistTrack.playlist_id)
        .join(Track, Track.id == PlaylistTrack.track_id)
        .join(Artist, Artist.id == Track.artist_id)
        .where(Playlist.owner_id == owner_id)
    ).all()
    df = pd.DataFrame(
        rows,
        columns=["playlist", "track_id", "title", "artist", "album", "year", "duration_ms", "added_at"],
    )
    df["year"] = pd.to_numeric(df["year"]).astype("Int64")
    df["duration_min"] = df.pop("duration_ms") / 60000
    df["added_at"] = pd.to_datetime(df["added_at"])
    return df[COLUMNS]


def frame_from_csvs(files: list[tuple[str, bytes]]) -> tuple[pd.DataFrame, list[str]]:
    """Monta a biblioteca direto de CSVs do Exportify, sem passar pelo banco.

    ``files`` é uma lista de (nome do arquivo, conteúdo). Devolve o DataFrame e a lista de
    mensagens de erro (um arquivo inválido não impede os outros de serem lidos).
    A mesma faixa (artista + título + álbum) recebe o mesmo ``track_id`` em todas as playlists.
    """
    from datetime import datetime

    from app.services import importer

    ids: dict[tuple[str, str, str], int] = {}
    rows, errors = [], []
    for filename, content in files:
        playlist = filename.rsplit(".", 1)[0]
        try:
            tracks, _skipped = importer.parse_playlist_csv(content)
        except importer.ImportFormatError as exc:
            errors.append(f"{filename}: {exc}")
            continue
        for t in tracks:
            key = (t.artist, t.title, t.album)
            track_id = ids.setdefault(key, len(ids) + 1)
            rows.append(
                (playlist, track_id, t.title, t.artist, t.album, t.release_year,
                 t.duration_ms / 60000, t.added_at or datetime(1970, 1, 1))
            )
    df = pd.DataFrame(
        rows, columns=["playlist", "track_id", "title", "artist", "album", "year", "duration_min", "added_at"]
    )
    df["year"] = pd.to_numeric(df["year"]).astype("Int64")
    df["added_at"] = pd.to_datetime(df["added_at"])
    # A mesma faixa repetida dentro de uma playlist conta uma vez só.
    return df.drop_duplicates(["playlist", "track_id"]).reset_index(drop=True), errors
