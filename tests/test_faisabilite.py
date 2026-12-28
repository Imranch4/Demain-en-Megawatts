import pandas as pd

from faisabilite import changements_d_heure, horaire, meme_heure_semaine_avant, trous


def test_trou_trouve():
    i = pd.Series(pd.date_range("2024-01-01", periods=5, freq="15min", tz="UTC")).drop(2)
    assert trous(i, "15min") == ["2024-01-01 00:30:00+00:00"]


def test_jours_de_23_et_25_heures():
    i = pd.Series(pd.date_range("2024-03-01", "2024-11-30", freq="15min", tz="UTC"))
    t = pd.DataFrame({"instant": i, "date": i.dt.tz_convert("Europe/Paris").dt.strftime("%Y-%m-%d")})
    r = changements_d_heure(t)
    assert {j: v["heures_reelles"] for j, v in r.items()} == {"2024-03-31": 23, "2024-10-27": 25}
    assert r["2024-10-27"]["heures_differentes"] == 25


def test_heure_incomplete_reste_vide():
    t = pd.DataFrame({"instant": pd.date_range("2024-01-01", periods=4, freq="30min", tz="UTC"),
                      "consommation": [10, 20, 30, None], "prevision_j1": [1, 1, 1, 1]})
    h = horaire(t)["consommation"]
    assert h.iloc[0] == 15 and pd.isna(h.iloc[1])


def test_semaine_avant_garde_l_heure_de_l_horloge():
    i = pd.date_range("2024-03-20", "2024-04-05", freq="1h", tz="UTC")
    s = pd.Series(i.tz_convert("Europe/Paris").hour, index=i)
    avant = meme_heure_semaine_avant(s)
    instant = pd.Timestamp("2024-04-02 18:00", tz="Europe/Paris").tz_convert("UTC")
    assert avant[instant] == 18
