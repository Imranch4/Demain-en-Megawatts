import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import modele


@pytest.fixture(scope="module")
def donnees():
    i = pd.date_range("2024-01-22", "2025-02-28 23:00", freq="h", tz="UTC")
    r = np.random.default_rng(0)
    t = pd.DataFrame({"heure_utc": i, "date_cible": i.date, "heure": i.hour, "jour_semaine": i.weekday + 1, "jour_annee": i.day_of_year})
    for c in modele.BASE + modele.CIEL:
        if c not in t:
            t[c] = False if c.startswith(("ferie", "veille", "lendemain", "pont", "vacances")) else r.normal(10, 5, len(t))
    t["conso_j7"] = 50_000 + 1000 * t["heure"]
    t["consommation_mw"] = t["conso_j7"] - 800 * (t["temperature"] - t["temperature_j7"])
    return modele.preparer(t)


def test_trois_mois_de_recul():
    assert modele.fin_apprentissage(dt.date(2024, 11, 1)) == dt.date(2024, 9, 1)
    assert modele.fin_apprentissage(dt.date(2025, 1, 1)) == dt.date(2024, 11, 1)


def test_le_modele_apprend_et_bat_la_regle_simple(donnees):
    p = modele.rejouer(donnees, [dt.date(2025, 1, 1)], modele.ESSAIS["3 avec colonnes calculées"])
    vrai = donnees.loc[p.index]
    assert len(p) == 31 * 24
    assert modele.mesurer(vrai["consommation_mw"], p)["erreur_mw"] < 0.3 * modele.mesurer(vrai["consommation_mw"], vrai["conso_j7"])["erreur_mw"]


def test_le_futur_ne_change_pas_la_prevision(donnees):
    essai, mois = modele.ESSAIS["10 droite puis arbres"], [dt.date(2025, 1, 1)]
    change = donnees.copy()
    change.loc[change["date_cible"] >= modele.fin_apprentissage(mois[0]), "consommation_mw"] = 1.0
    pd.testing.assert_series_equal(modele.rejouer(donnees, mois, essai), modele.rejouer(change, mois, essai))


def test_periode_du_test_refusee(donnees):
    with pytest.raises(ValueError, match="test final"):
        modele.rejouer(donnees, [modele.DEBUT_TEST], modele.ESSAIS["1 direct"])


def test_fourchette_par_saison():
    dates = pd.Series(pd.date_range("2025-01-01", "2025-12-31", freq="D"))
    reel = pd.Series(0.0, index=dates.index)
    prevu = modele.saison(dates).map({"froide": 1000.0, "douce": 200.0})
    assert modele.demi_largeurs(reel, prevu, dates) == {"douce": 200.0, "froide": 1000.0}


def test_rte_corrige_de_son_ecart_habituel(donnees):
    t = donnees.assign(prevision_rte_mw=donnees["consommation_mw"] - 1000 - 10 * donnees["heure"])
    p = modele.corriger_rte(t, [dt.date(2025, 1, 1)])
    assert (p - t.loc[p.index, "consommation_mw"]).abs().max() < 1e-6


def test_essais_sans_colonne_interdite():
    for essai in modele.ESSAIS.values():
        assert not {"prevision_rte_mw", "consommation_mw", "nature"} & set(essai["colonnes"])


def test_le_modele_fige_n_a_pas_change():
    fige = json.loads((Path(modele.__file__).parent / "modele_fige.json").read_text(encoding="utf-8"))
    assert modele.empreinte(fige["essai"]) == fige["empreinte"], "R14 : le modèle figé ne doit plus être modifié"


def test_tirage_des_semaines():
    dates = pd.Series(pd.date_range("2025-01-06", periods=70, freq="D"))
    un = pd.Series(100.0, index=dates.index)
    r = modele.tirer_des_semaines(un, un / 2, dates)
    assert (r["baisse_pct"], r["semaines"], r["part_des_tirages_ou_le_modele_gagne"]) == (50, 10, 1)
    bruit = pd.Series(np.random.default_rng(1).normal(100, 30, 70))
    assert 0.02 < modele.tirer_des_semaines(un, bruit, dates)["part_des_tirages_ou_le_modele_gagne"] < 0.98
