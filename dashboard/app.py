"""Painel de análise da biblioteca musical.   streamlit run dashboard/app.py"""

from __future__ import annotations

import base64
import html
import math
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # acha `app` e `analysis`

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import charts  # noqa: E402
from analysis import metrics  # noqa: E402
from app.database import Base  # noqa: E402
from app.seed import seed_demo  # noqa: E402
from app.services.library import frame_from_csvs, library_df  # noqa: E402

HERE = Path(__file__).resolve().parent

st.set_page_config(page_title="álbuns | análise", page_icon=":material/album:", layout="wide")
st.html(f"<style>{(HERE / 'style.css').read_text(encoding='utf-8')}</style>")


@st.cache_data(show_spinner=False)
def demo_library() -> pd.DataFrame:
    """Biblioteca fictícia da conta de exemplo, gerada em memória (nada vai para disco)."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        user = seed_demo(db, today=date(2026, 12, 7))
        return library_df(db, user.id)


def number(value: float, decimals: int = 0) -> str:
    return f"{value:,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _i32(n: int) -> int:
    n &= 0xFFFFFFFF
    return n - 0x100000000 if n & 0x80000000 else n


def cover(label: str) -> str:
    """Capa gerada para a playlist; é o mesmo desenho que a vitrine usa (nome igual, capa igual)."""
    x = 2166136261
    for c in label:
        x = ((x ^ ord(c)) * 16777619) & 0xFFFFFFFF
    n = x
    hue = n % 360

    def js_mod(a: int, b: int) -> int:  # o % do JavaScript mantém o sinal do dividendo
        return int(math.fmod(a, b))

    c1x, c1y, c1r = 20 + js_mod(_i32(n) >> 3, 60), 25 + js_mod(_i32(n) >> 7, 50), 38 + js_mod(_i32(n) >> 11, 20)
    c2x, c2y, c2r = 70 - js_mod(_i32(n) >> 5, 40), 80 - js_mod(_i32(n) >> 9, 30), 22 + js_mod(_i32(n) >> 13, 16)
    initial = html.escape((label.strip()[:1] or "?").upper())
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        f'<rect width="100" height="100" fill="hsl({hue} 38% 24%)"/>'
        f'<circle cx="{c1x}" cy="{c1y}" r="{c1r}" fill="hsl({(hue + 40) % 360} 50% 40%)" opacity=".85"/>'
        f'<circle cx="{c2x}" cy="{c2y}" r="{c2r}" fill="hsl({(hue + 190) % 360} 55% 62%)" opacity=".6"/>'
        f'<text x="50" y="64" text-anchor="middle" font-size="44" font-weight="800" fill="#ece9f2" '
        f'opacity=".9" font-family="system-ui,sans-serif">{initial}</text></svg>'
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def duration(minutes: float) -> str:
    total = int(round(minutes))
    return f"{total // 60} h {total % 60:02d} min" if total >= 60 else f"{total} min"


def section(key: str, title: str, text: str):
    """Seção em duas colunas: título e frase à esquerda, conteúdo à direita."""
    box = st.container(key=f"sec_{key}")
    left, right = box.columns([1, 2.1], gap="large")
    left.markdown(
        f'<h2 class="sec-title">{html.escape(title)}</h2><p class="sec-text">{text}</p>',
        unsafe_allow_html=True,
    )
    return right


def b(value: object) -> str:
    return f"<b>{html.escape(str(value))}</b>"


# --------------------------------------------------------------------------- #
LOGO = base64.b64encode((HERE / "static" / "logo.svg").read_bytes()).decode()
st.markdown(
    f'<h1 class="brand"><img src="data:image/svg+xml;base64,{LOGO}" alt="álbuns"></h1>',
    unsafe_allow_html=True,
)

source = st.segmented_control(
    "Origem dos dados",
    ["Conta de exemplo", "Meus CSVs"],
    default="Conta de exemplo",
    label_visibility="collapsed",
)

if source == "Meus CSVs":
    uploads = st.file_uploader(
        "CSVs do Exportify (um por playlist)",
        type="csv",
        accept_multiple_files=True,
        help="Exporte suas playlists em exportify.net. Os arquivos são lidos só nesta sessão e não são guardados.",
    )
    if not uploads:
        st.info("Envie um ou mais CSVs para ver a análise da sua biblioteca. Enquanto isso, veja a conta de exemplo.")
        st.stop()
    df, errors = frame_from_csvs([(u.name, u.getvalue()) for u in uploads])
    for message in errors:
        st.error(message)
    if df.empty:
        st.stop()
    note = "Estes números vêm dos CSVs que você enviou."
else:
    df = demo_library()
    note = "Dados fictícios, só para mostrar como fica."

overview = metrics.overview(df)
decades = metrics.by_decade(df)
artists = metrics.top_artists(df, 10)
months = metrics.additions_by_month(df)
overlaps = metrics.top_overlaps(df, 6)
playlists = metrics.playlist_table(df)
concentration = metrics.artist_concentration(df, 5)
lead_decade = decades.loc[decades["tracks"].idxmax()] if not decades.empty else None

# --- abertura: o resumo em uma frase ---------------------------------------- #
sentence = (
    f"São {b(number(overview['tracks']))} faixas de {b(number(overview['artists']))} artistas, "
    f"{b(number(overview['hours'], 1))} horas de música em {b(overview['playlists'])} playlists."
)
if overview["median_year"]:
    sentence += f" Metade foi lançada até {b(overview['median_year'])}"
    sentence += (
        f" e a década de {b(int(lead_decade['decade']))} é a que mais aparece."
        if lead_decade is not None else "."
    )
if overview["repeated_share"]:
    sentence += f" {b(number(overview['repeated_share'], 0) + '%')} das faixas estão em mais de uma playlist."
st.markdown(f'<p class="lead">{sentence}</p>', unsafe_allow_html=True)

# --- playlists --------------------------------------------------------------- #
tiles = "".join(
    f'<div class="tile"><img src="{cover(r.playlist)}" alt="">'
    f"<b>{html.escape(r.playlist)}</b><span>{r.tracks} faixas · {duration(r.minutes)}</span></div>"
    for r in playlists.itertuples()
)
with st.container(key="sec_playlists"):
    st.markdown(f'<h2 class="sec-title">Playlists</h2><div class="shelf">{tiles}</div>', unsafe_allow_html=True)

# --- épocas ------------------------------------------------------------------ #
if lead_decade is not None:
    right = section(
        "decades", "De que época é",
        f"A década de {b(int(lead_decade['decade']))} reúne {b(number(lead_decade['pct'], 0) + '%')} "
        "das faixas da biblioteca.",
    )
    right.plotly_chart(charts.decades_chart(decades), width="stretch", config=charts.CONFIG)

# --- artistas ---------------------------------------------------------------- #
if not artists.empty:
    right = section(
        "artists", "Quem mais aparece",
        f"Os cinco primeiros somam {b(number(concentration, 0) + '%')} das faixas. "
        f"{html.escape(str(artists.iloc[0]['artist']))} lidera, com {b(artists.iloc[0]['tracks'])}."
        if concentration is not None else "",
    )
    right.plotly_chart(charts.artists_chart(artists), width="stretch", config=charts.CONFIG)

# --- quando entrou ------------------------------------------------------------ #
if not months.empty and months["month"].iloc[0] != "1970-01":
    peak = months.loc[months["added"].idxmax()]
    right = section(
        "additions", "Quando entrou",
        f"O pico foi em {b(charts.month_label(peak['month']))}, com {b(peak['added'])} faixas adicionadas.",
    )
    right.plotly_chart(charts.additions_chart(months), width="stretch", config=charts.CONFIG)

# --- playlists parecidas ------------------------------------------------------ #
if not overlaps.empty:
    rows = "".join(
        f'<li><span class="duo"><img src="{cover(r.playlist_a)}" alt=""><img src="{cover(r.playlist_b)}" alt=""></span>'
        f'<div class="names">{html.escape(r.playlist_a)} <span>e</span> {html.escape(r.playlist_b)}'
        f'<div class="bar"><i style="width:{min(100, round(r.similarity * 100))}%"></i></div></div>'
        f'<div class="amount"><b>{r.shared}</b> em comum<br>{round(r.similarity * 100)}% iguais</div></li>'
        for r in overlaps.itertuples()
    )
    right = section(
        "pairs", "Playlists parecidas",
        "Quanto uma playlist repete a outra: faixas das duas, divididas pelas faixas somadas sem contar repetição.",
    )
    right.markdown(f'<ul class="pairs">{rows}</ul>', unsafe_allow_html=True)

st.markdown(f'<p class="source-note">{html.escape(note)}</p>', unsafe_allow_html=True)
