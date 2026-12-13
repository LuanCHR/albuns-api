"""Busca a capa de uma playlist pelo link público, via oEmbed do Spotify.

O oEmbed de *playlist* não está na documentação do Spotify (só show, episódio, artista,
álbum e faixa) e a miniatura pode vir vazia, então isto é "melhor esforço": qualquer
falha vira ``CoverLookupError`` e a vitrine continua com o mosaico.

Segurança: o endereço do oEmbed é fixo (nunca vem do usuário), o link da playlist é
validado por expressão regular e a imagem só é baixada de domínios do Spotify, por
https, sem seguir redirecionamentos, com limite de tamanho e de tempo.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request

OEMBED = "https://open.spotify.com/oembed"
PLAYLIST_LINK = re.compile(
    r"^https://open\.spotify\.com/(?:intl-[a-z]{2}/)?playlist/([A-Za-z0-9]{10,40})(?:\?.*)?$"
)
IMAGE_HOST_SUFFIXES = (".scdn.co", ".spotifycdn.com")
MAX_BYTES = 1024 * 1024
TIMEOUT = 8


class CoverLookupError(Exception):
    """Não foi possível obter a capa; a mensagem é segura para mostrar à pessoa."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # noqa: D102
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def _get(url: str, limit: int) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "albuns/2.0"})
    try:
        with _opener.open(request, timeout=TIMEOUT) as response:
            data = response.read(limit + 1)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise CoverLookupError("O Spotify não respondeu. Tente de novo mais tarde.") from exc
    if len(data) > limit:
        raise CoverLookupError("A imagem é grande demais.")
    return data


def playlist_url(link: str) -> str:
    """Endereço canônico da playlist (sem parâmetros) ou ``CoverLookupError``."""
    match = PLAYLIST_LINK.match(link.strip())
    if not match:
        raise CoverLookupError("Cole o link da playlist, no formato open.spotify.com/playlist/...")
    return f"https://open.spotify.com/playlist/{match.group(1)}"


def album_thumbnail_url(album_uri: str) -> str:
    """Endereço da capa de um álbum pelo oEmbed (esse sim documentado) ou ``CoverLookupError``."""
    match = re.fullmatch(r"spotify:album:([A-Za-z0-9]{10,40})", album_uri)
    if not match:
        raise CoverLookupError("URI de álbum inválida.")
    return _thumbnail(f"https://open.spotify.com/album/{match.group(1)}")


def fetch_playlist_cover(link: str) -> bytes:
    """Devolve os bytes da imagem da playlist ou levanta ``CoverLookupError``."""
    thumb = _thumbnail(playlist_url(link))
    return _get(thumb, MAX_BYTES)


def _thumbnail(canonical: str) -> str:
    raw = _get(f"{OEMBED}?{urllib.parse.urlencode({'url': canonical})}", 64 * 1024)
    try:
        thumb = json.loads(raw).get("thumbnail_url")
    except (ValueError, AttributeError):
        thumb = None
    if not thumb:
        raise CoverLookupError(
            "O Spotify não informou a capa (o oEmbed de playlist é instável). "
            "Envie a imagem manualmente."
        )
    parsed = urllib.parse.urlparse(thumb)
    host = parsed.hostname or ""
    if parsed.scheme != "https" or not host.endswith(IMAGE_HOST_SUFFIXES):
        raise CoverLookupError("O endereço da imagem não é do Spotify.")
    return thumb
