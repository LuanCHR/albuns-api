"""Vitrine pública (sem login) e importação em lote de CSVs."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Response, UploadFile, status
from sqlalchemy import select, update

from app.deps import CurrentUser, DbSession
from app.models import Playlist, PlaylistTrack, SavedAlbum, Track, User, utcnow
from app.schemas import (
    AlbumOut,
    BatchImportResult,
    FillCoversResult,
    FileImportResult,
    PlaylistDetail,
    Showcase,
)
from pydantic import BaseModel

from app.services import images, importer, spotify_cover
from app.services import playlists as service

public = APIRouter(prefix="/u", tags=["Vitrine pública"])
library = APIRouter(tags=["Minha biblioteca"])

MAX_CSV_BYTES = 2 * 1024 * 1024
MAX_COVER_BYTES = 1024 * 1024
COVER_TYPES = images.ALLOWED
MAX_FILES = 40


def _album_out(a: SavedAlbum) -> AlbumOut:
    return AlbumOut(
        id=a.id,
        name=a.name,
        artist=a.artist,
        release_year=a.release_year,
        total_tracks=a.total_tracks,
        image_url=a.image_url,
    )


def _profile(db: DbSession, handle: str) -> User:
    user = db.scalar(select(User).where(User.handle == handle.lower().lstrip("@")))
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Perfil não encontrado.")
    return user


def _public_playlist(db: DbSession, handle: str, playlist_id: int) -> Playlist:
    user = _profile(db, handle)
    playlist = db.get(Playlist, playlist_id)
    if playlist is None or playlist.owner_id != user.id or not playlist.is_public:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Playlist não encontrada.")
    return playlist


@public.get("/{handle}", response_model=Showcase)
def showcase(handle: str, db: DbSession) -> Showcase:
    """A vitrine de uma pessoa: playlists públicas e álbuns salvos."""
    user = _profile(db, handle)
    playlists = db.scalars(
        select(Playlist)
        .where(Playlist.owner_id == user.id, Playlist.is_public.is_(True))
        .order_by(Playlist.created_at.desc(), Playlist.id.desc())
    ).all()
    albums = db.scalars(
        select(SavedAlbum)
        .where(SavedAlbum.owner_id == user.id)
        .order_by(SavedAlbum.added_at.desc(), SavedAlbum.id.desc())
    ).all()
    return Showcase(
        name=user.name,
        handle=user.handle or "",
        bio=user.bio,
        has_avatar=user.has_avatar,
        playlists=[service.summarize(db, p) for p in playlists],
        albums=[_album_out(a) for a in albums],
    )


@public.get("/{handle}/avatar")
def public_avatar(handle: str, db: DbSession) -> Response:
    user = _profile(db, handle)
    db.refresh(user, attribute_names=["avatar_data"])
    if not user.avatar_data or not user.avatar_type:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Este perfil não tem foto.")
    return Response(
        user.avatar_data,
        media_type=user.avatar_type,
        headers={"Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff"},
    )


@public.get("/{handle}/playlists/{playlist_id}", response_model=PlaylistDetail)
def public_playlist(handle: str, playlist_id: int, db: DbSession) -> PlaylistDetail:
    return service.detail(db, _public_playlist(db, handle, playlist_id))


@public.get("/{handle}/playlists/{playlist_id}/cover")
def public_cover(handle: str, playlist_id: int, db: DbSession) -> Response:
    playlist = _public_playlist(db, handle, playlist_id)
    db.refresh(playlist, attribute_names=["cover_data"])
    if not playlist.cover_data or not playlist.cover_type:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Esta playlist não tem capa própria.")
    return Response(
        playlist.cover_data,
        media_type=playlist.cover_type,
        headers={"Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff"},
    )


# ---- Minha biblioteca ------------------------------------------------------ #
@library.put("/playlists/{playlist_id}/cover", status_code=status.HTTP_204_NO_CONTENT)
async def upload_cover(
    playlist_id: int, db: DbSession, user: CurrentUser, file: Annotated[UploadFile, File()]
) -> None:
    """Capa própria da playlist (PNG, JPG ou WebP, até 1 MB)."""
    playlist = db.get(Playlist, playlist_id)
    if playlist is None or playlist.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Playlist não encontrada.")
    data = await file.read(MAX_COVER_BYTES + 1)
    if len(data) > MAX_COVER_BYTES:
        raise HTTPException(413, "A capa precisa ter até 1 MB.")
    kind = images.sniff(data)
    if kind not in COVER_TYPES:
        raise HTTPException(422, "Envie uma imagem PNG, JPG ou WebP.")
    playlist.cover_data, playlist.cover_type = data, kind
    db.commit()


class CoverLink(BaseModel):
    url: str


@library.post("/playlists/{playlist_id}/cover/from-link", status_code=status.HTTP_204_NO_CONTENT)
def cover_from_link(
    playlist_id: int, data: CoverLink, db: DbSession, user: CurrentUser
) -> None:
    """Guarda o link da playlist no Spotify (para o botão "abrir no Spotify") e tenta buscar
    a capa por ele (melhor esforço). Se a capa falhar, o link continua salvo."""
    playlist = db.get(Playlist, playlist_id)
    if playlist is None or playlist.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Playlist não encontrada.")
    try:
        playlist.spotify_url = spotify_cover.playlist_url(data.url)
    except spotify_cover.CoverLookupError as exc:
        raise HTTPException(422, str(exc)) from exc
    db.commit()
    try:
        image = spotify_cover.fetch_playlist_cover(data.url)
    except spotify_cover.CoverLookupError as exc:
        raise HTTPException(422, f"Link salvo, mas a capa não veio: {exc}") from exc
    kind = images.sniff(image)
    if kind not in COVER_TYPES:
        raise HTTPException(422, "Link salvo, mas o Spotify devolveu algo que não é uma imagem aceita.")
    playlist.cover_data, playlist.cover_type = image, kind
    db.commit()


@library.delete("/playlists/{playlist_id}/cover", status_code=status.HTTP_204_NO_CONTENT)
def delete_cover(playlist_id: int, db: DbSession, user: CurrentUser) -> None:
    playlist = db.get(Playlist, playlist_id)
    if playlist is None or playlist.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Playlist não encontrada.")
    playlist.cover_data = playlist.cover_type = None
    db.commit()


@library.get("/albums", response_model=list[AlbumOut])
def my_albums(db: DbSession, user: CurrentUser) -> list[AlbumOut]:
    rows = db.scalars(
        select(SavedAlbum).where(SavedAlbum.owner_id == user.id).order_by(SavedAlbum.id.desc())
    ).all()
    return [_album_out(a) for a in rows]


@library.delete("/albums/{album_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_album(album_id: int, db: DbSession, user: CurrentUser) -> None:
    album = db.get(SavedAlbum, album_id)
    if album is None or album.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Álbum não encontrado.")
    db.delete(album)
    db.commit()


def _import_one(db: DbSession, user: User, filename: str, content: bytes) -> FileImportResult:
    kind = importer.detect_kind(content)
    if kind == "playlist":
        tracks, skipped = importer.parse_playlist_csv(content)
        name = (filename.rsplit(".", 1)[0].replace("_", " ").strip() or "Playlist importada")[:120]
        playlist = db.scalar(
            select(Playlist).where(Playlist.owner_id == user.id, Playlist.name == name)
        )
        if playlist is None:
            playlist = Playlist(owner_id=user.id, name=name)
            db.add(playlist)
            db.flush()
        # Reimportar o mesmo arquivo atualiza a playlist: faixas já existentes são ignoradas.
        imported = sum(service.add_track(db, playlist, t) for t in tracks)
        return FileImportResult(
            filename=filename, kind="playlist", name=name, imported=imported,
            skipped=skipped + (len(tracks) - imported),
            without_cover=sum(1 for t in tracks if not t.image_url),
        )
    if kind == "albums":
        albums, skipped = importer.parse_albums_csv(content)
        existing = {
            (a.name, a.artist): a
            for a in db.scalars(select(SavedAlbum).where(SavedAlbum.owner_id == user.id))
        }
        imported = 0
        for item in albums:
            key = (item["name"], item["artist"])
            if key in existing:
                skipped += 1
                continue
            album = SavedAlbum(owner_id=user.id, **{**item, "added_at": item["added_at"] or utcnow()})
            db.add(album)
            existing[key] = album
            imported += 1
        db.flush()
        return FileImportResult(
            filename=filename, kind="albums", name="Álbuns salvos", imported=imported, skipped=skipped
        )
    raise importer.ImportFormatError(
        "Não reconheci este CSV. Use arquivos exportados pelo Exportify (playlists ou álbuns)."
    )


@library.post("/library/import", response_model=BatchImportResult)
async def import_library(
    db: DbSession, user: CurrentUser, files: Annotated[list[UploadFile], File()]
) -> BatchImportResult:
    """Importa vários CSVs do Exportify de uma vez. Cada arquivo é reconhecido sozinho
    (playlist ou álbuns salvos) e um arquivo com problema não derruba os outros."""
    if len(files) > MAX_FILES:
        raise HTTPException(413, f"Envie até {MAX_FILES} arquivos por vez.")
    results: list[FileImportResult] = []
    for upload in files:
        filename = upload.filename or "arquivo.csv"
        content = await upload.read(MAX_CSV_BYTES + 1)
        if len(content) > MAX_CSV_BYTES:
            results.append(FileImportResult(filename=filename, kind="erro", error="Arquivo maior que 2 MB."))
            continue
        try:
            results.append(_import_one(db, user, filename, content))
        except importer.ImportFormatError as exc:
            results.append(FileImportResult(filename=filename, kind="erro", error=str(exc)))
    db.commit()
    return BatchImportResult(results=results)


FILL_BATCH = 20


@library.post("/library/fill-covers", response_model=FillCoversResult)
def fill_covers(db: DbSession, user: CurrentUser) -> FillCoversResult:
    """Busca, pelo oEmbed de álbum do Spotify, a capa das faixas que vieram sem imagem no CSV.
    Faz até 20 álbuns por chamada; o painel repete até acabar."""
    uris = db.scalars(
        select(Track.album_uri)
        .join(PlaylistTrack, PlaylistTrack.track_id == Track.id)
        .join(Playlist, Playlist.id == PlaylistTrack.playlist_id)
        .where(
            Playlist.owner_id == user.id,
            Track.image_url.is_(None),
            Track.album_uri.is_not(None),
        )
        .distinct()
    ).all()
    filled = failed = 0
    for uri in uris[:FILL_BATCH]:
        try:
            thumb = spotify_cover.album_thumbnail_url(uri)
        except spotify_cover.CoverLookupError:
            failed += 1
            # marca como tentado para não repetir para sempre; fica sem capa
            db.execute(update(Track).where(Track.album_uri == uri).values(album_uri=None))
            continue
        db.execute(update(Track).where(Track.album_uri == uri).values(image_url=thumb))
        filled += 1
    db.commit()
    return FillCoversResult(filled=filled, failed=failed, remaining=max(len(uris) - FILL_BATCH, 0))
