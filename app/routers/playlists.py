from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.deps import CurrentUser, DbSession
from app.models import Playlist, PlaylistTrack
from app.schemas import (
    ImportResult,
    PlaylistCreate,
    PlaylistDetail,
    PlaylistSummary,
    PlaylistUpdate,
    TrackIn,
)
from app.services import importer
from app.services import playlists as service

router = APIRouter(prefix="/playlists", tags=["Playlists"])

MAX_UPLOAD_BYTES = 2 * 1024 * 1024


def _owned(db: DbSession, user: CurrentUser, playlist_id: int) -> Playlist:
    """Busca a playlist do usuário. Playlist de outra pessoa responde 404, não 403,
    para não revelar que ela existe."""
    playlist = db.get(Playlist, playlist_id)
    if playlist is None or playlist.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Playlist não encontrada.")
    return playlist


def _name_taken() -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, "Você já tem uma playlist com esse nome.")


@router.get("", response_model=list[PlaylistSummary])
def list_playlists(
    db: DbSession,
    user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[PlaylistSummary]:
    rows = db.scalars(
        select(Playlist)
        .where(Playlist.owner_id == user.id)
        .order_by(Playlist.created_at.desc(), Playlist.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [service.summarize(db, p) for p in rows]


@router.post("", response_model=PlaylistSummary, status_code=status.HTTP_201_CREATED)
def create_playlist(data: PlaylistCreate, db: DbSession, user: CurrentUser) -> PlaylistSummary:
    playlist = Playlist(owner_id=user.id, **data.model_dump())
    db.add(playlist)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _name_taken() from None
    return service.summarize(db, playlist)


@router.post("/import", response_model=ImportResult, status_code=status.HTTP_201_CREATED)
async def import_playlist(
    db: DbSession,
    user: CurrentUser,
    file: Annotated[UploadFile, File(description="CSV exportado pelo Exportify")],
    name: Annotated[str | None, Query(max_length=120)] = None,
) -> ImportResult:
    """Cria uma playlist a partir de um CSV do Exportify. Sem ``name``, usa o nome do arquivo."""
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Arquivo maior que 2 MB.")
    try:
        tracks, skipped = importer.parse_playlist_csv(content)
    except importer.ImportFormatError as exc:
        raise HTTPException(422, str(exc)) from exc

    playlist_name = (name or (file.filename or "Playlist importada").rsplit(".", 1)[0]).strip()
    playlist = Playlist(owner_id=user.id, name=playlist_name or "Playlist importada")
    db.add(playlist)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise _name_taken() from None

    imported = sum(service.add_track(db, playlist, t) for t in tracks)
    skipped += len(tracks) - imported
    db.commit()
    return ImportResult(
        playlist=service.summarize(db, playlist), imported=imported, skipped=skipped
    )


@router.get("/{playlist_id}", response_model=PlaylistDetail)
def get_playlist(playlist_id: int, db: DbSession, user: CurrentUser) -> PlaylistDetail:
    return service.detail(db, _owned(db, user, playlist_id))


@router.patch("/{playlist_id}", response_model=PlaylistSummary)
def update_playlist(
    playlist_id: int, data: PlaylistUpdate, db: DbSession, user: CurrentUser
) -> PlaylistSummary:
    playlist = _owned(db, user, playlist_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        if field == "name" and value is None:
            continue
        setattr(playlist, field, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _name_taken() from None
    return service.summarize(db, playlist)


@router.delete("/{playlist_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_playlist(playlist_id: int, db: DbSession, user: CurrentUser) -> None:
    db.delete(_owned(db, user, playlist_id))
    db.commit()


@router.post(
    "/{playlist_id}/tracks", response_model=PlaylistDetail, status_code=status.HTTP_201_CREATED
)
def add_track(playlist_id: int, data: TrackIn, db: DbSession, user: CurrentUser) -> PlaylistDetail:
    playlist = _owned(db, user, playlist_id)
    if not service.add_track(db, playlist, data):
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "A faixa já está nesta playlist.")
    db.commit()
    return service.detail(db, playlist)


@router.delete("/{playlist_id}/tracks/{track_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_track(playlist_id: int, track_id: int, db: DbSession, user: CurrentUser) -> None:
    playlist = _owned(db, user, playlist_id)
    entry = db.get(PlaylistTrack, (playlist.id, track_id))
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Faixa não encontrada nesta playlist.")
    db.delete(entry)
    db.commit()
