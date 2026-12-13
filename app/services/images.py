"""Verificação de imagens enviadas: o tipo vem dos primeiros bytes, não do que o envio declara."""

from __future__ import annotations

ALLOWED = {"image/jpeg", "image/png", "image/webp"}


def sniff(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None
