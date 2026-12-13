"""Modelo de dados.

users 1--N playlists N--N tracks N--1 artists
(a ligação playlist-faixa é a tabela playlist_tracks, que guarda quando e em que
posição a faixa entrou na playlist).
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    """Agora em UTC, sem fuso (o SQLite não guarda fuso; tudo no banco é UTC)."""
    return datetime.now(UTC).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    handle: Mapped[str | None] = mapped_column(String(30), unique=True, index=True)
    bio: Mapped[str | None] = mapped_column(String(280))
    avatar_data: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    avatar_type: Mapped[str | None] = mapped_column(String(20))
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    @property
    def has_avatar(self) -> bool:
        return self.avatar_type is not None

    playlists: Mapped[list[Playlist]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )
    saved_albums: Mapped[list[SavedAlbum]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )


class Playlist(Base):
    __tablename__ = "playlists"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(String(500))
    genre: Mapped[str | None] = mapped_column(String(60))
    is_public: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    # Capa enviada pela pessoa (o Exportify não exporta a capa da playlist).
    cover_data: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    cover_type: Mapped[str | None] = mapped_column(String(20))
    spotify_url: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    owner: Mapped[User] = relationship(back_populates="playlists")
    entries: Mapped[list[PlaylistTrack]] = relationship(
        back_populates="playlist",
        cascade="all, delete-orphan",
        order_by="PlaylistTrack.position",
    )

    __table_args__ = (UniqueConstraint("owner_id", "name", name="uq_playlist_owner_name"),)


class Artist(Base):
    __tablename__ = "artists"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)

    tracks: Mapped[list[Track]] = relationship(back_populates="artist")


class Track(Base):
    __tablename__ = "tracks"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    album: Mapped[str] = mapped_column(String(300), default="", server_default="")
    release_year: Mapped[int | None] = mapped_column(Integer)
    image_url: Mapped[str | None] = mapped_column(String(500))
    album_uri: Mapped[str | None] = mapped_column(String(60))
    duration_ms: Mapped[int] = mapped_column(Integer)
    artist_id: Mapped[int] = mapped_column(
        ForeignKey("artists.id", ondelete="RESTRICT"), index=True
    )

    artist: Mapped[Artist] = relationship(back_populates="tracks")

    __table_args__ = (
        UniqueConstraint("title", "artist_id", "album", name="uq_track_identity"),
        CheckConstraint("duration_ms > 0", name="ck_track_duration_positive"),
        CheckConstraint(
            "release_year IS NULL OR (release_year BETWEEN 1900 AND 2100)",
            name="ck_track_year_range",
        ),
    )


class PlaylistTrack(Base):
    __tablename__ = "playlist_tracks"

    playlist_id: Mapped[int] = mapped_column(
        ForeignKey("playlists.id", ondelete="CASCADE"), primary_key=True
    )
    track_id: Mapped[int] = mapped_column(
        ForeignKey("tracks.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    added_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    position: Mapped[int] = mapped_column(Integer, default=0)

    playlist: Mapped[Playlist] = relationship(back_populates="entries")
    track: Mapped[Track] = relationship()


class SavedAlbum(Base):
    """Álbum salvo na biblioteca (CSV de álbuns do Exportify)."""

    __tablename__ = "saved_albums"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(300))
    artist: Mapped[str] = mapped_column(String(200))
    release_year: Mapped[int | None] = mapped_column(Integer)
    total_tracks: Mapped[int | None] = mapped_column(Integer)
    image_url: Mapped[str | None] = mapped_column(String(500))
    added_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    owner: Mapped[User] = relationship(back_populates="saved_albums")

    __table_args__ = (
        UniqueConstraint("owner_id", "name", "artist", name="uq_saved_album_identity"),
    )
