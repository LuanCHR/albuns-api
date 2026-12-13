"""Regras de negócio das playlists (sem nada de HTTP)."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Artist, Playlist, PlaylistTrack, Track, utcnow
from app.schemas import PlaylistDetail, PlaylistSummary, TrackIn, TrackOut


def get_or_create_artist(db: Session, name: str) -> Artist:
    # Comparação exata, a mesma regra das restrições UNIQUE do banco. (O lower() do
    # SQLite só trata letras sem acento, então não serve para nomes em português.)
    artist = db.scalar(select(Artist).where(Artist.name == name))
    if artist is None:
        artist = Artist(name=name)
        db.add(artist)
        db.flush()
    return artist


def get_or_create_track(db: Session, data: TrackIn) -> Track:
    artist = get_or_create_artist(db, data.artist)
    track = db.scalar(
        select(Track).where(
            Track.artist_id == artist.id,
            Track.title == data.title,
            Track.album == data.album,
        )
    )
    if track is None:
        track = Track(
            title=data.title,
            album=data.album,
            release_year=data.release_year,
            image_url=data.image_url,
            album_uri=data.album_uri,
            duration_ms=data.duration_ms,
            artist_id=artist.id,
        )
        db.add(track)
        db.flush()
    else:
        if track.image_url is None and data.image_url:
            track.image_url = data.image_url
        if track.album_uri is None and data.album_uri:
            track.album_uri = data.album_uri
    return track


def add_track(db: Session, playlist: Playlist, data: TrackIn) -> bool:
    """Coloca a faixa na playlist. Devolve False se ela já estava lá."""
    track = get_or_create_track(db, data)
    already = db.get(PlaylistTrack, (playlist.id, track.id))
    if already is not None:
        return False
    position = (
        db.scalar(
            select(func.coalesce(func.max(PlaylistTrack.position), -1)).where(
                PlaylistTrack.playlist_id == playlist.id
            )
        )
        + 1
    )
    db.add(
        PlaylistTrack(
            playlist_id=playlist.id,
            track_id=track.id,
            added_at=data.added_at or utcnow(),
            position=position,
        )
    )
    db.flush()
    return True


def covers_of(db: Session, playlist: Playlist, limit: int = 4) -> list[str]:
    """Até ``limit`` capas de álbuns diferentes, na ordem da playlist (mosaico)."""
    urls = db.scalars(
        select(Track.image_url)
        .join(PlaylistTrack, PlaylistTrack.track_id == Track.id)
        .where(PlaylistTrack.playlist_id == playlist.id, Track.image_url.is_not(None))
        .order_by(PlaylistTrack.position)
    ).all()
    return list(dict.fromkeys(urls))[:limit]


def summarize(db: Session, playlist: Playlist) -> PlaylistSummary:
    count, total_ms = db.execute(
        select(func.count(), func.coalesce(func.sum(Track.duration_ms), 0))
        .select_from(PlaylistTrack)
        .join(Track, Track.id == PlaylistTrack.track_id)
        .where(PlaylistTrack.playlist_id == playlist.id)
    ).one()
    covers = covers_of(db, playlist)
    return PlaylistSummary(
        is_public=playlist.is_public,
        has_cover=playlist.cover_type is not None,
        spotify_url=playlist.spotify_url,
        covers=covers,
        id=playlist.id,
        name=playlist.name,
        description=playlist.description,
        genre=playlist.genre,
        created_at=playlist.created_at,
        track_count=count,
        total_minutes=round(total_ms / 60000, 1),
    )


def detail(db: Session, playlist: Playlist) -> PlaylistDetail:
    rows = db.execute(
        select(PlaylistTrack, Track, Artist)
        .join(Track, Track.id == PlaylistTrack.track_id)
        .join(Artist, Artist.id == Track.artist_id)
        .where(PlaylistTrack.playlist_id == playlist.id)
        .order_by(PlaylistTrack.position)
    ).all()
    tracks = [
        TrackOut(
            id=track.id,
            title=track.title,
            artist=artist.name,
            album=track.album,
            release_year=track.release_year,
            duration_ms=track.duration_ms,
            added_at=entry.added_at,
            position=entry.position,
            image_url=track.image_url,
        )
        for entry, track, artist in rows
    ]
    return PlaylistDetail(**summarize(db, playlist).model_dump(), tracks=tracks)
