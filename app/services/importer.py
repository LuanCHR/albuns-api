"""Importação de playlists a partir de um CSV no formato do Exportify.

O Exportify (exportify.net) exporta playlists do Spotify em CSV. As colunas usadas
aqui são: nome da faixa, artista(s), álbum, data de lançamento, duração em ms e
data em que a faixa foi adicionada. Os nomes das colunas são comparados sem
diferenciar maiúsculas, e algumas variações comuns são aceitas.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime

from pydantic import ValidationError

from app.schemas import TrackIn

ALIASES = {
    "title": ("track name", "name", "title"),
    "artist": ("artist name(s)", "artist name", "artists", "artist"),
    "album": ("album name", "album"),
    "release": ("release date", "album release date", "year"),
    "duration": ("track duration (ms)", "duration (ms)", "duration_ms", "duration"),
    "added": ("added at", "added_at"),
    "image": ("album image url", "image url", "image"),
    "album_uri": ("album uri",),
    "total_tracks": ("total tracks",),
    "album_artist": ("album artist name(s)", "album artist name"),
}


class ImportFormatError(ValueError):
    """O arquivo não parece um CSV de playlist válido."""


def _pick(row: dict[str, str], names: tuple[str, ...]) -> str:
    for name in names:
        if name in row and row[name].strip():
            return row[name].strip()
    return ""


def _year(text: str) -> int | None:
    head = text[:4]
    return int(head) if head.isdigit() else None


def _added_at(text: str) -> datetime | None:
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def parse_playlist_csv(content: bytes) -> tuple[list[TrackIn], int]:
    """Devolve (faixas válidas, quantidade de linhas ignoradas)."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ImportFormatError("O arquivo precisa estar em UTF-8.") from exc

    reader = csv.DictReader(io.StringIO(text))
    headers = {(name or "").strip().lower() for name in reader.fieldnames or []}
    missing = [
        label
        for label, key in (("nome da faixa", "title"), ("artista", "artist"))
        if not headers.intersection(ALIASES[key])
    ]
    if missing:
        raise ImportFormatError(
            "CSV sem as colunas obrigatórias: " + ", ".join(missing) + "."
        )

    tracks: list[TrackIn] = []
    skipped = 0
    for raw in reader:
        row = {(k or "").strip().lower(): (v or "") for k, v in raw.items()}
        artist = _pick(row, ALIASES["artist"]).split(";")[0].strip()
        duration = _pick(row, ALIASES["duration"])
        try:
            tracks.append(
                TrackIn(
                    title=_pick(row, ALIASES["title"]),
                    artist=artist,
                    album=_pick(row, ALIASES["album"]),
                    release_year=_year(_pick(row, ALIASES["release"])),
                    duration_ms=int(float(duration)) if duration else 0,
                    added_at=_added_at(_pick(row, ALIASES["added"])),
                    image_url=_pick(row, ALIASES["image"]) or None,
                    album_uri=_pick(row, ALIASES["album_uri"]) or None,
                )
            )
        except (ValidationError, ValueError):
            skipped += 1
    return tracks, skipped


def _headers(text: str) -> set[str]:
    first = text.lstrip("\ufeff").split("\n", 1)[0]
    return {h.strip().lower() for h in next(csv.reader([first]), [])}


def detect_kind(content: bytes) -> str:
    """'playlist' (tem coluna de faixa), 'albums' (CSV de álbuns salvos) ou 'desconhecido'."""
    try:
        headers = _headers(content.decode("utf-8-sig"))
    except UnicodeDecodeError:
        return "desconhecido"
    if headers.intersection(ALIASES["title"]) and headers.intersection(ALIASES["artist"]):
        return "playlist"
    if headers.intersection(ALIASES["album"]) and (
        headers.intersection(ALIASES["album_artist"]) or headers.intersection(ALIASES["artist"])
    ):
        return "albums"
    return "desconhecido"


def parse_albums_csv(content: bytes) -> tuple[list[dict], int]:
    """CSV de álbuns salvos do Exportify -> lista de dicts. Devolve (álbuns, ignorados)."""
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
    albums: list[dict] = []
    skipped = 0
    for raw in reader:
        row = {(k or "").strip().lower(): (v or "") for k, v in raw.items()}
        name = _pick(row, ALIASES["album"])
        artist = (_pick(row, ALIASES["album_artist"]) or _pick(row, ALIASES["artist"]))
        artist = artist.split(";")[0].strip()
        if not name or not artist:
            skipped += 1
            continue
        image = _pick(row, ALIASES["image"])
        total = _pick(row, ALIASES["total_tracks"])
        albums.append(
            {
                "name": name[:300],
                "artist": artist[:200],
                "release_year": _year(_pick(row, ("album release date", "release date"))),
                "total_tracks": int(total) if total.isdigit() else None,
                "image_url": image if image.startswith("https://") else None,
                "added_at": _added_at(_pick(row, ALIASES["added"])),
            }
        )
    return albums, skipped
