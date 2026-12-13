"""Análises da biblioteca musical (funções puras sobre DataFrames).

Todas recebem o DataFrame de ``app.services.library.library_df`` (uma linha por
faixa em cada playlist) e não conhecem banco, API nem Streamlit, o que as torna
fáceis de testar.

Regra geral: uma faixa que está em duas playlists conta uma vez nos totais da
biblioteca, e uma vez em cada playlist nas análises por playlist.
"""

from __future__ import annotations

import pandas as pd


def _unique_tracks(df: pd.DataFrame) -> pd.DataFrame:
    return df.drop_duplicates("track_id")


def overview(df: pd.DataFrame) -> dict:
    """Totais da biblioteca. Com a biblioteca vazia, tudo zero e médias ``None``."""
    if df.empty:
        return {"playlists": 0, "tracks": 0, "artists": 0, "hours": 0.0,
                "median_year": None, "repeated_share": None}
    tracks = _unique_tracks(df)
    appearances = df.groupby("track_id")["playlist"].nunique()
    years = tracks["year"].dropna()
    return {
        "playlists": int(df["playlist"].nunique()),
        "tracks": int(len(tracks)),
        "artists": int(tracks["artist"].nunique()),
        "hours": round(float(tracks["duration_min"].sum()) / 60, 1),
        "median_year": int(years.median()) if len(years) else None,
        "repeated_share": round(float((appearances > 1).mean()) * 100, 1),
    }


def by_decade(df: pd.DataFrame) -> pd.DataFrame:
    """Faixas por década de lançamento, incluindo décadas vazias entre a primeira e a última."""
    columns = ["decade", "tracks", "pct"]
    years = _unique_tracks(df)["year"].dropna().astype(int)
    if years.empty:
        return pd.DataFrame(columns=columns)
    decades = (years // 10) * 10
    counts = decades.value_counts()
    full = range(int(decades.min()), int(decades.max()) + 10, 10)
    out = pd.DataFrame({"decade": list(full)})
    out["tracks"] = out["decade"].map(counts).fillna(0).astype(int)
    out["pct"] = (out["tracks"] / out["tracks"].sum() * 100).round(1)
    return out


def top_artists(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Artistas com mais faixas na biblioteca (desempate por nome, para ser estável)."""
    columns = ["artist", "tracks", "minutes", "pct"]
    if df.empty:
        return pd.DataFrame(columns=columns)
    tracks = _unique_tracks(df)
    out = (
        tracks.groupby("artist")
        .agg(tracks=("track_id", "count"), minutes=("duration_min", "sum"))
        .reset_index()
        .sort_values(["tracks", "artist"], ascending=[False, True])
        .head(n)
    )
    out["minutes"] = out["minutes"].round(1)
    out["pct"] = (out["tracks"] / len(tracks) * 100).round(1)
    return out.reset_index(drop=True)[columns]


def artist_concentration(df: pd.DataFrame, n: int = 5) -> float | None:
    """Percentual das faixas que pertence aos ``n`` artistas mais frequentes."""
    if df.empty:
        return None
    top = top_artists(df, n)
    return round(float(top["pct"].sum()), 1)


def additions_by_month(df: pd.DataFrame) -> pd.DataFrame:
    """Faixas adicionadas por mês, com meses sem adição preenchidos com zero."""
    columns = ["month", "added", "cumulative"]
    if df.empty:
        return pd.DataFrame(columns=columns)
    months = df["added_at"].dt.to_period("M")
    counts = months.value_counts().sort_index()
    full = pd.period_range(counts.index.min(), counts.index.max(), freq="M")
    out = pd.DataFrame({"month": full.astype(str)})
    out["added"] = counts.reindex(full, fill_value=0).to_numpy()
    out["cumulative"] = out["added"].cumsum()
    return out


def playlist_overlap(df: pd.DataFrame) -> pd.DataFrame:
    """Matriz de similaridade (índice de Jaccard, 0 a 1) entre as playlists.

    Jaccard = faixas em comum / faixas somadas das duas, sem repetir.
    """
    sets = df.groupby("playlist")["track_id"].agg(set)
    names = list(sets.index)
    matrix = pd.DataFrame(0.0, index=names, columns=names)
    for a in names:
        for b in names:
            union = len(sets[a] | sets[b])
            matrix.loc[a, b] = len(sets[a] & sets[b]) / union if union else 0.0
    return matrix.round(3)


def top_overlaps(df: pd.DataFrame, n: int = 5) -> pd.DataFrame:
    """Os pares de playlists com mais faixas em comum."""
    columns = ["playlist_a", "playlist_b", "shared", "similarity"]
    sets = df.groupby("playlist")["track_id"].agg(set)
    names = sorted(sets.index)
    rows = []
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            shared = len(sets[a] & sets[b])
            if shared:
                rows.append((a, b, shared, round(shared / len(sets[a] | sets[b]), 3)))
    out = pd.DataFrame(rows, columns=columns)
    return out.sort_values(["shared", "playlist_a"], ascending=[False, True]).head(n).reset_index(drop=True)


def playlist_table(df: pd.DataFrame) -> pd.DataFrame:
    """Resumo por playlist: faixas, duração, artistas e ano mediano."""
    columns = ["playlist", "tracks", "minutes", "artists", "median_year"]
    if df.empty:
        return pd.DataFrame(columns=columns)
    out = (
        df.groupby("playlist")
        .agg(
            tracks=("track_id", "count"),
            minutes=("duration_min", "sum"),
            artists=("artist", "nunique"),
            median_year=("year", lambda s: s.dropna().median()),
        )
        .reset_index()
        .sort_values(["tracks", "playlist"], ascending=[False, True])
    )
    out["minutes"] = out["minutes"].round(1)
    out["median_year"] = out["median_year"].round().astype("Int64")
    return out.reset_index(drop=True)[columns]
