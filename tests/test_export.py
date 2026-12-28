import datetime as dt

import pandas as pd
import pytest

from exporter_power_bi import erreurs, journees


@pytest.fixture
def large():
    return pd.DataFrame({"periode": "Test final", "date": [dt.date(2026, 1, 1), dt.date(2026, 1, 2)], "heure": [0, 0], "reel": [100.0, 200.0],
                         "modele": [110.0, 150.0], "bas": [90.0, 140.0], "haut": [130.0, 160.0], "regle_simple": [100.0, 100.0],
                         "rte_brut": [90.0, 190.0], "rte_corrige": [None, 200.0], "temperature": [2.0, 21.0], "temperature_j7": [3.0, 3.0]})


def test_erreurs_une_ligne_par_methode_connue(large):
    e = erreurs(large)
    assert len(e) == 7  # RTE corrigé manque une fois
    m = e[e["methode"] == "Notre modèle"]
    assert m["erreur"].tolist() == [10, 50] and m["dans_fourchette"].tolist() == [1, 0]
    assert m["temperature_classe"].tolist() == ["Moins de 2 °C", "Plus de 20 °C"]


def test_journees_la_pire_en_premier(large):
    j = journees(large).set_index("date")
    assert j.loc[dt.date(2026, 1, 2), "rang"] == 1 and j.loc[dt.date(2026, 1, 2), "sens"] == "Trop bas"
