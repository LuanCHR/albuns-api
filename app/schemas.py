"""Contratos de entrada e saída da API (Pydantic)."""

from __future__ import annotations

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


# ---- Autenticação ---------------------------------------------------------- #
class UserCreate(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    handle: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9_-]{2,29}$")

    @field_validator("email")
    @classmethod
    def lower_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("handle", mode="before")
    @classmethod
    def lower_handle(cls, value):
        return value.strip().lower().lstrip("@") if isinstance(value, str) else value


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    handle: str | None = None
    bio: str | None = None
    has_avatar: bool = False
    created_at: datetime


HANDLE_PATTERN = r"^[a-z0-9][a-z0-9_-]{2,29}$"


class ProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    handle: str | None = Field(default=None, pattern=HANDLE_PATTERN)
    bio: str | None = Field(default=None, max_length=280)

    @field_validator("handle", mode="before")
    @classmethod
    def lower_handle(cls, value):
        return value.strip().lower().lstrip("@") if isinstance(value, str) else value


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---- Faixas ---------------------------------------------------------------- #
class TrackIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    artist: str = Field(min_length=1, max_length=200)
    album: str = Field(default="", max_length=300)
    release_year: int | None = Field(default=None, ge=1900, le=2100)
    duration_ms: int = Field(gt=0, le=6 * 60 * 60 * 1000)
    added_at: datetime | None = None
    image_url: str | None = Field(default=None, max_length=500)
    album_uri: str | None = Field(default=None, max_length=60)

    @field_validator("album_uri")
    @classmethod
    def valid_album_uri(cls, value: str | None) -> str | None:
        value = (value or "").strip()
        return value if re.fullmatch(r"spotify:album:[A-Za-z0-9]{10,40}", value) else None

    @field_validator("image_url")
    @classmethod
    def https_only(cls, value: str | None) -> str | None:
        # só links https viram imagem na vitrine (nada de javascript: ou data:)
        value = (value or "").strip()
        return value if value.startswith("https://") else None

    @field_validator("title", "artist", "album")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class TrackOut(BaseModel):
    id: int
    title: str
    artist: str
    album: str
    release_year: int | None
    duration_ms: int
    added_at: datetime
    position: int
    image_url: str | None = None


# ---- Playlists ------------------------------------------------------------- #
class PlaylistCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    genre: str | None = Field(default=None, max_length=60)


class PlaylistUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    genre: str | None = Field(default=None, max_length=60)
    is_public: bool | None = None


class PlaylistSummary(BaseModel):
    id: int
    name: str
    description: str | None
    genre: str | None
    created_at: datetime
    track_count: int
    total_minutes: float
    is_public: bool = True
    has_cover: bool = False
    spotify_url: str | None = None
    covers: list[str] = []  # até 4 capas de álbum, para o mosaico


class PlaylistDetail(PlaylistSummary):
    tracks: list[TrackOut]


class ImportResult(BaseModel):
    playlist: PlaylistSummary
    imported: int
    skipped: int


# ---- Vitrine --------------------------------------------------------------- #
class AlbumOut(BaseModel):
    id: int
    name: str
    artist: str
    release_year: int | None
    total_tracks: int | None
    image_url: str | None


class Showcase(BaseModel):
    name: str
    handle: str
    bio: str | None
    has_avatar: bool = False
    playlists: list[PlaylistSummary]
    albums: list[AlbumOut]


class FileImportResult(BaseModel):
    filename: str
    kind: str  # "playlist" | "albums" | "erro"
    name: str | None = None
    imported: int = 0
    skipped: int = 0
    without_cover: int = 0  # faixas deste arquivo sem endereço de capa
    error: str | None = None


class BatchImportResult(BaseModel):
    results: list[FileImportResult]


class FillCoversResult(BaseModel):
    filled: int  # álbuns que ganharam capa nesta rodada
    failed: int  # álbuns que o Spotify não devolveu
    remaining: int  # álbuns ainda sem capa e ainda não tentados
