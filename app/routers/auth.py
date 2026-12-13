from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.deps import CurrentUser, DbSession
from app.models import User
from app.schemas import ProfileUpdate, Token, UserCreate, UserOut
from app.security import create_access_token, hash_password, verify_password
from app.services import images

router = APIRouter(prefix="/auth", tags=["Autenticação"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(data: UserCreate, db: DbSession) -> User:
    """Cria uma conta. O e-mail é único."""
    if db.scalar(select(User).where(User.email == data.email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Este e-mail já está cadastrado.")
    if data.handle and db.scalar(select(User).where(User.handle == data.handle)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Este endereço já está em uso.")
    user = User(
        email=data.email,
        name=data.name.strip(),
        handle=data.handle,
        password_hash=hash_password(data.password),
    )
    db.add(user)
    db.commit()
    return user


@router.post("/login", response_model=Token)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession) -> Token:
    """Troca e-mail (campo ``username``) e senha por um token de acesso."""
    user = db.scalar(select(User).where(User.email == form.username.strip().lower()))
    if user is None or not verify_password(form.password, user.password_hash):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "E-mail ou senha incorretos.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user


@router.patch("/me", response_model=UserOut)
def update_me(data: ProfileUpdate, db: DbSession, user: CurrentUser) -> User:
    """Muda nome, endereço público (``handle``) e bio."""
    for field, value in data.model_dump(exclude_unset=True).items():
        if field in ("name", "handle") and value is None:
            continue
        setattr(user, field, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Este endereço já está em uso.") from None
    return user


MAX_AVATAR_BYTES = 512 * 1024


@router.put("/me/avatar", status_code=status.HTTP_204_NO_CONTENT)
async def upload_avatar(
    db: DbSession, user: CurrentUser, file: Annotated[UploadFile, File()]
) -> None:
    """Foto de perfil (PNG, JPG ou WebP, até 512 KB)."""
    data = await file.read(MAX_AVATAR_BYTES + 1)
    if len(data) > MAX_AVATAR_BYTES:
        raise HTTPException(413, "A foto precisa ter até 512 KB.")
    kind = images.sniff(data)
    if kind not in images.ALLOWED:
        raise HTTPException(422, "Envie uma imagem PNG, JPG ou WebP.")
    user.avatar_data, user.avatar_type = data, kind
    db.commit()


@router.delete("/me/avatar", status_code=status.HTTP_204_NO_CONTENT)
def delete_avatar(db: DbSession, user: CurrentUser) -> None:
    user.avatar_data = user.avatar_type = None
    db.commit()
