import pandas as pd
import pytest

from analysis import metrics


def frame(rows):
    df = pd.DataFrame(
        rows, columns=["playlist", "track_id", "title", "artist", "album", "year", "duration_min", "added_at"]
    )
    df["year"] = pd.to_numeric(df["year"]).astype("Int64")
    df["added_at"] = pd.to_datetime(df["added_at"])
    return df


@pytest.fixture
def df():
    return frame(
        [
            ("A", 1, "t1", "X", "", 1994, 3.0, "2026-01-10"),
            ("A", 2, "t2", "X", "", 1996, 4.0, "2026-01-20"),
            ("A", 3, "t3", "Y", "", 2011, 2.0, "2026-04-02"),
            ("B", 1, "t1", "X", "", 1994, 3.0, "2026-04-05"),  # t1 também está em A
            ("B", 4, "t4", "Z", "", None, 5.0, "2026-04-06"),
        ]
    )


@pytest.fixture
def empty():
    return frame([])


def test_overview(df):
    out = metrics.overview(df)
    assert out["playlists"] == 2
    assert out["tracks"] == 4  # t1 conta uma vez
    assert out["artists"] == 3
    assert out["hours"] == pytest.approx((3 + 4 + 2 + 5) / 60, abs=0.05)
    assert out["median_year"] == 1996  # ignora a faixa sem ano
    assert out["repeated_share"] == 25.0  # 1 de 4 faixas está em duas playlists


def test_overview_vazio_nao_inventa_numeros(empty):
    out = metrics.overview(empty)
    assert out["tracks"] == 0 and out["hours"] == 0.0
    assert out["median_year"] is None and out["repeated_share"] is None


def test_by_decade_preenche_decadas_vazias(df):
    out = metrics.by_decade(df)
    assert out["decade"].tolist() == [1990, 2000, 2010]
    assert out["tracks"].tolist() == [2, 0, 1]
    assert out["pct"].tolist() == [66.7, 0.0, 33.3]


def test_by_decade_sem_anos(empty):
    assert metrics.by_decade(empty).empty


def test_top_artists_ordem_e_desempate(df):
    out = metrics.top_artists(df)
    assert out["artist"].tolist() == ["X", "Y", "Z"]  # X tem 2; Y e Z empatam por nome
    assert out["tracks"].tolist() == [2, 1, 1]
    assert out.loc[0, "pct"] == 50.0
    assert len(metrics.top_artists(df, n=1)) == 1


def test_concentracao(df, empty):
    assert metrics.artist_concentration(df, n=1) == 50.0
    assert metrics.artist_concentration(df, n=10) == 100.0
    assert metrics.artist_concentration(empty) is None


def test_additions_by_month_preenche_meses_sem_adicao(df):
    out = metrics.additions_by_month(df)
    assert out["month"].tolist() == ["2026-01", "2026-02", "2026-03", "2026-04"]
    assert out["added"].tolist() == [2, 0, 0, 3]
    assert out["cumulative"].tolist() == [2, 2, 2, 5]


def test_overlap_jaccard(df):
    m = metrics.playlist_overlap(df)
    assert m.loc["A", "A"] == 1.0
    assert m.loc["A", "B"] == m.loc["B", "A"]
    # A = {1,2,3}, B = {1,4}: em comum 1, união 4
    assert m.loc["A", "B"] == 0.25


def test_top_overlaps(df):
    out = metrics.top_overlaps(df)
    assert out.to_dict("records") == [
        {"playlist_a": "A", "playlist_b": "B", "shared": 1, "similarity": 0.25}
    ]


def test_top_overlaps_sem_faixas_em_comum():
    only = frame([("A", 1, "t", "X", "", 2000, 3.0, "2026-01-01"), ("B", 2, "u", "Y", "", 2001, 3.0, "2026-01-01")])
    assert metrics.top_overlaps(only).empty


def test_playlist_table(df):
    out = metrics.playlist_table(df).set_index("playlist")
    assert out.loc["A", "tracks"] == 3 and out.loc["A", "minutes"] == 9.0
    assert out.loc["B", "artists"] == 2
    assert out.loc["B", "median_year"] == 1994
