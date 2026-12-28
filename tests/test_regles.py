import datetime as dt

import pytest

import regles

UTC = dt.timezone.utc


@pytest.mark.parametrize("maintenant, attendu", [
    (dt.datetime(2026, 1, 10, 10, 59, tzinfo=UTC), dt.date(2026, 1, 10)),  # 11 h 59 à Paris
    (dt.datetime(2026, 1, 10, 11, 0, tzinfo=UTC), dt.date(2026, 1, 11)),   # 12 h en hiver
    (dt.datetime(2026, 7, 10, 10, 0, tzinfo=UTC), dt.date(2026, 7, 11)),   # 12 h en été
    (dt.datetime(2026, 1, 10, 23, 30, tzinfo=UTC), dt.date(2026, 1, 11)),  # déjà le 11 à Paris
])
def test_date_a_prevoir(maintenant, attendu):
    assert regles.date_a_prevoir(maintenant) == attendu


def test_limite_suit_l_heure_d_ete():
    assert regles.limite_conso(dt.date(2026, 1, 11)).hour == 10
    assert regles.limite_conso(dt.date(2026, 7, 11)).hour == 9


def test_jours_de_23_et_25_heures():
    ete, hiver = dt.date(2025, 3, 30), dt.date(2025, 10, 26)
    assert (regles.nb_heures(ete, ete), regles.nb_heures(hiver, hiver)) == (23, 25)
    assert regles.nb_heures(dt.date(2025, 1, 1), dt.date(2025, 12, 31)) == 8760
