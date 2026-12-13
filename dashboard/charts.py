"""Gráficos do painel (Plotly, tema escuro).

Regra visual: o acento âmbar marca *o que importa* (a década dominante, o mês de
pico, o artista líder); o resto fica em cinza-azulado. Nada de arco-íris.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

FONT = '"DM Sans Web", "DM Sans", system-ui, -apple-system, "Segoe UI", sans-serif'
INK = "#F4F5F7"
MUTED = "#9AA1AE"
GRID = "#252A33"
SLATE = "#4B5566"
ACCENT = "#F2B84B"
SURFACE = "#181B21"

CONFIG = {"displayModeBar": False}


def _base(fig: go.Figure, height: int, top: int = 8) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=0, r=8, t=top, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, size=13, color=MUTED),
        separators=",.",
        showlegend=False,
        hoverlabel=dict(bgcolor="#242933", bordercolor=GRID, font=dict(family=FONT, size=13, color=INK)),
    )
    return fig


def _emphasis(values: list[float]) -> list[str]:
    """Acento só na maior barra (a primeira em caso de empate)."""
    top = max(values) if values else None
    marked = False
    colors = []
    for v in values:
        if v == top and not marked:
            colors.append(ACCENT)
            marked = True
        else:
            colors.append(SLATE)
    return colors


def decades_chart(decades: pd.DataFrame) -> go.Figure:
    labels = [f"{d}s" for d in decades["decade"]]
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=decades["tracks"],
            marker=dict(color=_emphasis(decades["tracks"].tolist()), cornerradius=4),
            text=decades["tracks"],
            textposition="outside",
            textfont=dict(color=INK, size=13),
            cliponaxis=False,
            customdata=decades["pct"],
            hovertemplate="%{x}<br><b>%{y} faixas</b> (%{customdata:.1f}%)<extra></extra>",
        )
    )
    fig.update_layout(bargap=0.4)
    fig.update_xaxes(showgrid=False, linecolor=GRID, ticks="", tickfont=dict(color=MUTED))
    fig.update_yaxes(visible=False, range=[0, float(decades["tracks"].max()) * 1.18])
    return _base(fig, height=340, top=20)


def artists_chart(artists: pd.DataFrame) -> go.Figure:
    data = artists.sort_values(["tracks", "artist"], ascending=[False, True])
    fig = go.Figure(
        go.Bar(
            x=data["tracks"],
            y=data["artist"],
            orientation="h",
            marker=dict(color=_emphasis(data["tracks"].tolist()), cornerradius=4),
            text=data["tracks"],
            textposition="outside",
            textfont=dict(color=INK, size=13),
            cliponaxis=False,
            customdata=data[["minutes", "pct"]].to_numpy(),
            hovertemplate="%{y}<br><b>%{x} faixas</b>, %{customdata[0]:.0f} min (%{customdata[1]:.1f}% da biblioteca)<extra></extra>",
        )
    )
    fig.update_layout(bargap=0.4)
    fig.update_xaxes(visible=False, range=[0, float(data["tracks"].max()) * 1.15])
    fig.update_yaxes(autorange="reversed", showgrid=False, linecolor=GRID, ticks="",
                     tickfont=dict(color=INK, size=13))
    return _base(fig, height=max(280, 30 * len(data) + 20))


def additions_chart(months: pd.DataFrame) -> go.Figure:
    fig = go.Figure(
        go.Bar(
            x=months["month"],
            y=months["added"],
            marker=dict(color=_emphasis(months["added"].tolist()), cornerradius=3),
            customdata=months["cumulative"],
            hovertemplate="%{x}<br><b>%{y} faixas adicionadas</b><br>Total acumulado: %{customdata}<extra></extra>",
        )
    )
    fig.update_layout(bargap=0.3)
    fig.update_xaxes(showgrid=False, linecolor=GRID, ticks="", tickfont=dict(color=MUTED),
                     tickangle=0, nticks=8)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, ticks="", tickfont=dict(color=MUTED))
    return _base(fig, height=280, top=12)


def overlap_heatmap(matrix: pd.DataFrame) -> go.Figure:
    z = matrix.where(~pd.DataFrame(
        [[i == j for j in range(len(matrix))] for i in range(len(matrix))],
        index=matrix.index, columns=matrix.columns,
    )) * 100  # a diagonal (playlist com ela mesma) fica vazia
    text = [["" if i == j else f"{z.iloc[i, j]:.0f}%" for j in range(len(z))] for i in range(len(z))]
    fig = go.Figure(
        go.Heatmap(
            z=z.to_numpy(),
            x=list(matrix.columns),
            y=list(matrix.index),
            colorscale=[[0, "#1E232C"], [1, ACCENT]],
            zmin=0,
            zmax=max(float(z.max().max() or 0), 1.0),
            xgap=3,
            ygap=3,
            showscale=False,
            text=text,
            texttemplate="%{text}",
            textfont=dict(size=12, color=INK),
            hovertemplate="%{y} e %{x}<br><b>%{z:.1f}% das faixas em comum</b><extra></extra>",
        )
    )
    fig.update_xaxes(side="top", tickangle=-30, showgrid=False, ticks="", tickfont=dict(color=MUTED, size=12))
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="", tickfont=dict(color=INK, size=12))
    return _base(fig, height=470, top=120)
