"""Painel de análise da biblioteca musical.   streamlit run dashboard/app.py"""

from __future__ import annotations

import html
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


def panel_title(title: str, note: str | None = None) -> None:
    text = f'<p class="panel-title">{html.escape(title)}</p>'
    if note:
        text += f'<p class="panel-note">{html.escape(note)}</p>'
    st.markdown(text, unsafe_allow_html=True)


def kpi_strip(cells: list[tuple[str, str, str]]) -> None:
    body = "".join(
        f'<div class="cell"><div class="cell-label">{html.escape(label)}</div>'
        f'<div class="cell-value">{html.escape(value)}</div>'
        f'<div class="cell-note">{html.escape(note)}</div></div>'
        for label, value, note in cells
    )
    st.markdown(f'<div class="strip">{body}</div>', unsafe_allow_html=True)


def number(value: float, decimals: int = 0) -> str:
    return f"{value:,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")


# --------------------------------------------------------------------------- #
st.title("álbuns")
st.markdown(
    '<p class="page-sub">Análise da sua biblioteca musical: o que você mais ouve, de que época '
    "e quando adicionou cada faixa.</p>",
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
    st.caption("Mostrando a sua biblioteca.")
else:
    df = demo_library()
    st.caption("Mostrando dados fictícios gerados para demonstração.")

overview = metrics.overview(df)
decades = metrics.by_decade(df)
artists = metrics.top_artists(df, 10)
months = metrics.additions_by_month(df)
overlaps = metrics.top_overlaps(df, 6)
playlists = metrics.playlist_table(df)
concentration = metrics.artist_concentration(df, 5)

lead_decade = decades.loc[decades["tracks"].idxmax()] if not decades.empty else None
kpi_strip(
    [
        ("Faixas únicas", number(overview["tracks"]), f"em {overview['playlists']} playlists"),
        ("Artistas", number(overview["artists"]),
         f"os 5 primeiros somam {number(concentration, 1)}% das faixas" if concentration is not None else ""),
        ("Horas de música", number(overview["hours"], 1),
         f"{number(overview['repeated_share'], 1)}% das faixas estão em mais de uma playlist"
         if overview["repeated_share"] is not None else ""),
        ("Ano mediano", str(overview["median_year"] or "-"),
         f"década dominante: {int(lead_decade['decade'])}s" if lead_decade is not None else ""),
    ]
)

left, right = st.columns(2, gap="medium")
with left:
    with st.container(key="panel_decades"):
        panel_title("Faixas por década de lançamento", "Em destaque, a década que mais aparece.")
        if decades.empty:
            st.caption("Nenhuma faixa com ano de lançamento.")
        else:
            st.plotly_chart(charts.decades_chart(decades), width="stretch", config=charts.CONFIG)
with right:
    with st.container(key="panel_artists"):
        panel_title("Artistas com mais faixas", "Faixas únicas por artista; passe o mouse para ver os minutos.")
        st.plotly_chart(charts.artists_chart(artists), width="stretch", config=charts.CONFIG)

st.write("")
with st.container(key="panel_additions"):
    panel_title("Quando você adicionou faixas", "Faixas adicionadas por mês. Em destaque, o mês de pico.")
    if months.empty or months["month"].iloc[0] == "1970-01":
        st.caption("Os CSVs enviados não têm a data de adição (coluna Added At).")
    else:
        st.plotly_chart(charts.additions_chart(months), width="stretch", config=charts.CONFIG)

st.write("")
with st.container(key="panel_overlap"):
    panel_title(
        "Playlists parecidas",
        "Percentual de faixas em comum entre duas playlists (faixas das duas ÷ faixas somadas, sem repetir).",
    )
    if playlists.shape[0] < 2:
        st.caption("Envie ao menos duas playlists para comparar.")
    else:
        st.plotly_chart(
            charts.overlap_heatmap(metrics.playlist_overlap(df)), width="stretch", config=charts.CONFIG
        )

st.write("")
left, right = st.columns(2, gap="medium")
with left:
    with st.container(key="panel_pairs"):
        panel_title("Pares com mais faixas em comum")
        if overlaps.empty:
            st.caption("Nenhuma faixa aparece em mais de uma playlist.")
        else:
            pairs = overlaps.assign(similarity=(overlaps["similarity"] * 100).round().astype(int))
            st.dataframe(
                pairs.rename(columns={"playlist_a": "Playlist", "playlist_b": "Outra playlist",
                                      "shared": "Em comum", "similarity": "Similaridade"}),
                hide_index=True,
                width="stretch",
                column_config={"Similaridade": st.column_config.NumberColumn(format="%d%%")},
            )
with right:
    with st.container(key="panel_playlists"):
        panel_title("Suas playlists")
        st.dataframe(
            playlists.assign(minutes=playlists["minutes"].round().astype(int)).rename(columns={"playlist": "Playlist", "tracks": "Faixas", "minutes": "Minutos",
                                      "artists": "Artistas", "median_year": "Ano mediano"}),
            hide_index=True,
            width="stretch",
        )
