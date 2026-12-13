"""Biblioteca de exemplo, determinística e inteiramente fictícia.

Artistas, faixas e playlists são gerados a partir de listas de palavras: nenhuma
corresponde a música ou artista real. Servem para conhecer a API e o painel sem
depender da conta de ninguém.

    python -m app.seed [--reset]
"""

from __future__ import annotations

import argparse
import random
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Playlist, SavedAlbum, User
from app.schemas import TrackIn
from app.security import hash_password
from app.services import playlists as service

DEMO_EMAIL = "demo@albuns.dev"
DEMO_PASSWORD = "demo-password"

_PREFIX = ["Maré", "Vento", "Noite", "Cinza", "Aurora", "Linha", "Sal", "Lume", "Pedra",
           "Rio", "Brasa", "Neblina", "Farol", "Cobre", "Areia", "Trovão"]
_SUFFIX = ["Alta", "do Norte", "Azul", "Velha", "Clara", "em Chamas", "Distante", "de Ouro"]
_TITLE_A = ["Estrada", "Janela", "Verão", "Sombra", "Memória", "Domingo", "Cidade", "Tempestade",
            "Segredo", "Caminho", "Reflexo", "Silêncio", "Horizonte", "Poeira", "Costa", "Eco"]
_TITLE_B = ["de Cobre", "sem Fim", "Acesa", "da Manhã", "Lenta", "Perdida", "ao Contrário",
            "de Vidro", "Longa", "do Sul", "Quieta", "em Fuga", "Dourada", "Esquecida"]
_ALBUM = ["Rotas", "Quintal", "Maré Cheia", "Voltas", "Lado B", "Faróis", "Rascunhos",
          "Última Estação", "Ao Vivo em Casa", "Contraluz"]

# (nome, gênero, quantos artistas "preferidos", faixas)
_PLAYLISTS = [
    ("Madrugada", "Indie", 9, 46),
    ("Estrada", "Rock", 8, 52),
    ("Treino", "Eletrônica", 7, 38),
    ("Estudo", "Instrumental", 6, 34),
    ("Churrasco de domingo", "Pagode", 8, 44),
    ("Clássicos", "MPB", 9, 50),
    ("Descobertas do ano", "Variado", 12, 30),
    ("Fim de tarde", "Soul", 7, 36),
]


def _artists(rng: random.Random, count: int = 38) -> list[dict]:
    names = [f"{p} {s}" for p in _PREFIX for s in _SUFFIX]
    rng.shuffle(names)
    artists = []
    for name in names[:count]:
        debut = rng.randint(1972, 2022)
        albums = []
        for album in rng.sample(_ALBUM, rng.randint(1, 3)):
            albums.append((album, min(2026, debut + rng.randint(0, 12))))
        artists.append({"name": name, "albums": albums, "weight": rng.paretovariate(1.4)})
    return artists


def _tracks_of(rng: random.Random, artist: dict) -> list[dict]:
    titles: set[str] = set()
    out = []
    for album, year in artist["albums"]:
        for _ in range(rng.randint(3, 7)):
            title = f"{rng.choice(_TITLE_A)} {rng.choice(_TITLE_B)}"
            if title in titles:
                continue
            titles.add(title)
            out.append(
                {
                    "title": title,
                    "artist": artist["name"],
                    "album": album,
                    "release_year": year,
                    "duration_ms": int(rng.gauss(215, 45) * 1000) // 1000 * 1000 + rng.randint(0, 999),
                }
            )
    return out


def seed_demo(db: Session, today: date | None = None, rng_seed: int = 7) -> User:
    """Cria (ou devolve, se já existir) a conta de demonstração com a biblioteca de exemplo."""
    existing = db.scalar(select(User).where(User.email == DEMO_EMAIL))
    if existing is not None:
        return existing

    rng = random.Random(rng_seed)
    today = today or datetime.now(UTC).date()
    user = User(
        email=DEMO_EMAIL,
        name="Conta de demonstração",
        handle="demo",
        bio="Biblioteca fictícia para conhecer a vitrine.",
        password_hash=hash_password(DEMO_PASSWORD),
    )
    db.add(user)
    db.flush()

    artists = _artists(rng)
    catalog = {a["name"]: _tracks_of(rng, a) for a in artists}

    for index, (name, genre, favourites, size) in enumerate(_PLAYLISTS):
        weights = [a["weight"] for a in artists]
        chosen = rng.choices(artists, weights=weights, k=favourites * 2)
        # dict.fromkeys tira repetidos mantendo a ordem (um set variaria entre execuções)
        preferred = list(dict.fromkeys(a["name"] for a in chosen))[:favourites]
        pool = [t for n in preferred for t in catalog[n]]
        outsiders = [t for n, ts in catalog.items() if n not in preferred for t in ts]
        picks = rng.sample(pool, min(len(pool), int(size * 0.85)))
        picks += rng.sample(outsiders, size - len(picks))

        created = today - timedelta(days=rng.randint(60, 1000) if index else 1000)
        playlist = Playlist(
            owner_id=user.id,
            name=name,
            genre=genre,
            description=f"Playlist de exemplo ({genre.lower()}).",
            created_at=datetime.combine(created, time(12)),
        )
        db.add(playlist)
        db.flush()

        span = max((today - created).days, 1)
        moments = sorted(
            datetime.combine(created, time(9)) + timedelta(days=span * rng.betavariate(1.2, 2.4),
                                                           minutes=rng.randint(0, 600))
            for _ in picks
        )
        for track, moment in zip(picks, moments, strict=True):
            service.add_track(db, playlist, TrackIn(**track, added_at=moment))
    for artist in artists[:14]:
        album, year = artist["albums"][0]
        db.add(
            SavedAlbum(
                owner_id=user.id,
                name=album,
                artist=artist["name"],
                release_year=year,
                total_tracks=rng.randint(8, 14),
                added_at=datetime.combine(today - timedelta(days=rng.randint(5, 900)), time(10)),
            )
        )
    db.commit()
    return user


def main() -> None:
    from app.database import SessionLocal

    parser = argparse.ArgumentParser(description="Carrega a conta e a biblioteca de exemplo.")
    parser.add_argument("--reset", action="store_true", help="apaga a conta de exemplo antes")
    args = parser.parse_args()
    with SessionLocal() as db:
        if args.reset:
            old = db.scalar(select(User).where(User.email == DEMO_EMAIL))
            if old is not None:
                db.delete(old)
                db.commit()
        seed_demo(db)
    print(f"Pronto. Entre com {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()
