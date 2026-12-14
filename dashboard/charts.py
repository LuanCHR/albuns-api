"""Gráficos do painel (Plotly), nas cores do site.

Uma cor só: o azul (#A4BBFF) marca o maior valor e o resto fica em roxo apagado.
Cada barra tem o valor escrito ao lado, sem eixo nem grade.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

FONT = '"DM Sans Web", "DM Sans", system-ui, -apple-system, "Segoe UI", sans-serif'
INK = "#ECE9F2"
MUTED = "#A9A5B8"
GRID = "#2C2A39"
DIM = "#3F3C58"
BLUE = "#A4BBFF"

CONFIG = {"displayModeBar": False}

MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def month_label(period: str) -> str:
    """'2025-03' vira 'mar/25'."""
    year, month = period.split("-")
    return f"{MONTHS[int(month) - 1]}/{year[2:]}"


def _base(fig: go.Figure, height: int, top: int = 4) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=0, r=8, t=top, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, size=13, color=MUTED),
        separators=",.",
        showlegend=False,
        hoverlabel=dict(bgcolor="#1C1A25", bordercolor=GRID, font=dict(family=FONT, size=13, color=INK)),
    )
    return fig


def _emphasis(values: list[float]) -> list[str]:
    """Azul só na maior barra (a primeira em caso de empate)."""
    top = max(values) if values else None
    marked = False
    colors = []
    for v in values:
        if v == top and not marked:
            colors.append(BLUE)
            marked = True
        else:
            colors.append(DIM)
    return colors


def decades_chart(decades: pd.DataFrame) -> go.Figure:
    labels = [f"{d}s" for d in decades["decade"]]
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=decades["tracks"],
            marker=dict(color=_emphasis(decades["tracks"].tolist())),
            text=decades["tracks"],
            textposition="outside",
            textfont=dict(color=INK, size=13),
            cliponaxis=False,
            customdata=decades["pct"],
            hovertemplate="%{x}<br><b>%{y} faixas</b> (%{customdata:.1f}%)<extra></extra>",
        )
    )
    fig.update_layout(bargap=0.35)
    fig.update_xaxes(showgrid=False, linecolor=GRID, ticks="", tickfont=dict(color=MUTED))
    fig.update_yaxes(visible=False, range=[0, float(decades["tracks"].max()) * 1.18])
    return _base(fig, height=300, top=20)


def artists_chart(artists: pd.DataFrame) -> go.Figure:
    data = artists.sort_values(["tracks", "artist"], ascending=[False, True])
    fig = go.Figure(
        go.Bar(
            x=data["tracks"],
            y=data["artist"],
            orientation="h",
            marker=dict(color=_emphasis(data["tracks"].tolist())),
            text=data["tracks"],
            textposition="outside",
            textfont=dict(color=INK, size=13),
            cliponaxis=False,
            customdata=data[["minutes", "pct"]].to_numpy(),
            hovertemplate="%{y}<br><b>%{x} faixas</b>, %{customdata[0]:.0f} min (%{customdata[1]:.1f}% da biblioteca)<extra></extra>",
        )
    )
    fig.update_layout(bargap=0.35)
    fig.update_xaxes(visible=False, range=[0, float(data["tracks"].max()) * 1.12])
    fig.update_yaxes(autorange="reversed", showgrid=False, linecolor=GRID, ticks="",
                     tickfont=dict(color=INK, size=13))
    return _base(fig, height=max(260, 30 * len(data) + 20))


def additions_chart(months: pd.DataFrame) -> go.Figure:
    labels = [month_label(m) for m in months["month"]]
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=months["added"],
            marker=dict(color=_emphasis(months["added"].tolist())),
            customdata=months["cumulative"],
            hovertemplate="%{x}<br><b>%{y} faixas adicionadas</b><br>Total até aqui: %{customdata}<extra></extra>",
        )
    )
    fig.update_layout(bargap=0.25)
    fig.update_xaxes(showgrid=False, linecolor=GRID, ticks="", tickfont=dict(color=MUTED),
                     tickangle=0, nticks=7)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, ticks="", tickfont=dict(color=MUTED), nticks=4)
    return _base(fig, height=260, top=10)
