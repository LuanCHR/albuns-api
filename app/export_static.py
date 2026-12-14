"""Gera a vitrine como site estático (para o GitHub Pages).

    python -m app.export_static --handle demo --out site

Lê o banco, pega só o que é público (playlists marcadas como públicas, álbuns salvos,
nome, bio e foto) e escreve uma pasta com HTML, CSS, JS e arquivos JSON. Nada de
e-mail, senha ou playlist privada entra na pasta.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from sqlalchemy import select

from app.database import SessionLocal
from app.models import User
from app.routers import vitrine

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
EXT = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif"}


def _page() -> str:
    """O index.html da vitrine, com caminhos relativos (o Pages serve em /nome-do-repositorio/)."""
    html = (WEB / "index.html").read_text(encoding="utf-8")
    html = html.replace('href="/static/', 'href="static/').replace('src="/static/', 'src="static/')
    html = html.replace('<a class="brand" href="/" aria-label="álbuns, página inicial" data-link>', '<a class="brand" aria-label="álbuns">')
    return html


def export(handle: str, out: Path) -> dict:
    handle = handle.lower().lstrip("@")
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.handle == handle)) is None:
            raise SystemExit(f"Não existe ninguém com o endereço '{handle}'.")
        data = vitrine.showcase(handle, db).model_dump(mode="json")

        if out.exists():
            if any(out.iterdir()) and not (out / "data" / "showcase.json").exists():
                raise SystemExit(f"'{out}' já existe e não é uma exportação anterior; escolha outra pasta.")
            shutil.rmtree(out)
        (out / "data" / "playlists").mkdir(parents=True)
        (out / "media").mkdir()

        if data["has_avatar"]:
            res = vitrine.public_avatar(handle, db)
            name = f"media/avatar.{EXT.get(res.media_type, 'img')}"
            (out / name).write_bytes(res.body)
            data["avatar_url"] = name

        for pl in data["playlists"]:
            if pl["has_cover"]:
                res = vitrine.public_cover(handle, pl["id"], db)
                name = f"media/capa-{pl['id']}.{EXT.get(res.media_type, 'img')}"
                (out / name).write_bytes(res.body)
                pl["cover_url"] = name
            detail = vitrine.public_playlist(handle, pl["id"], db).model_dump(mode="json")
            (out / "data" / "playlists" / f"{pl['id']}.json").write_text(
                json.dumps(detail, ensure_ascii=False), encoding="utf-8"
            )

    (out / "data" / "showcase.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    shutil.copytree(WEB / "static", out / "static")
    (out / "static" / "config.js").write_text(
        f"window.ALBUNS_STATIC = {json.dumps({'handle': handle})};\n", encoding="utf-8"
    )
    page = _page().replace(
        '<script src="static/app.js" defer></script>',
        '<script src="static/config.js"></script>\n<script src="static/app.js" defer></script>',
    )
    (out / "index.html").write_text(page, encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return {"playlists": len(data["playlists"]), "albums": len(data["albums"])}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Exporta a vitrine para um site estático.")
    parser.add_argument("--handle", required=True, help="endereço da vitrine (ex.: demo)")
    parser.add_argument("--out", default="site", help="pasta de saída (será recriada)")
    args = parser.parse_args(argv)
    out = Path(args.out).resolve()
    stats = export(args.handle, out)
    print(f"Pronto: {stats['playlists']} playlists e {stats['albums']} álbuns em {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
