"""Le modèle : préparation des colonnes, apprentissage mois par mois, mesures d'erreur.

Tourne dans Databricks et sur le PC (tests). Aucun lien avec Spark.
"""
import datetime as dt
import hashlib
import json

import lightgbm as lgb
import numpy as np
import pandas as pd

DEBUT_TEST, FIN_TEST = dt.date(2025, 11, 1), dt.date(2026, 10, 31)  # R12
MOIS_REGLAGE = [d.date() for d in pd.date_range("2024-11-01", "2025-10-01", freq="MS")]
MOIS_TEST = [d.date() for d in pd.date_range("2025-11-01", "2026-10-01", freq="MS")]

BASE = ["heure", "jour_semaine", "jour_annee", "ferie", "veille_ferie", "lendemain_ferie", "pont",
        "vacances_a", "vacances_b", "vacances_c", "conso_j2", "conso_j7", "conso_j14", "conso_moyenne_j2",
        "conso_matin_j1", "conso_matin_j8", "temperature", "temperature_72h", "temperature_j2", "temperature_j7"]
DERIVEES = ["ferie_j7", "pont_j7", "ferie_j2", "vacances", "vacances_j7", "ecart_temperature_j7", "ecart_matin", "froid", "froid_72h"]
CIEL = ["ensoleillement", "nuages", "vent"]
REGLAGES = {"n_estimators": 400, "learning_rate": 0.05, "num_leaves": 31, "min_child_samples": 40,
            "objective": "l2", "random_state": 0, "verbose": -1}

# La liste des essais, écrite avant de voir le premier résultat.
ESSAIS = {
    "1 direct": {"cible": "direct", "colonnes": BASE},
    "2 écart à la semaine d'avant": {"cible": "ecart", "colonnes": BASE},
    "3 avec colonnes calculées": {"cible": "ecart", "colonnes": BASE + DERIVEES},
    "4 avec soleil, nuages, vent": {"cible": "ecart", "colonnes": BASE + DERIVEES + CIEL},
    "5 sans jour de l'année": {"cible": "ecart", "colonnes": [c for c in BASE + DERIVEES + CIEL if c != "jour_annee"]},
    "6 erreur absolue": {"cible": "ecart", "colonnes": BASE + DERIVEES + CIEL, "reglages": {"objective": "l1"}},
    "7 arbres plus petits": {"cible": "ecart", "colonnes": BASE + DERIVEES + CIEL,
                             "reglages": {"num_leaves": 12, "min_child_samples": 80, "n_estimators": 700}},
    "8 tirage de colonnes": {"cible": "ecart", "colonnes": BASE + DERIVEES + CIEL,
                             "reglages": {"colsample_bytree": 0.5, "subsample": 0.7, "subsample_freq": 1, "n_estimators": 600}},
}

# Deuxième et dernière série, écrite après l'analyse des erreurs de la première :
# les arbres ne prolongent pas l'effet du froid au-delà de ce qu'ils ont vu.
_SANS_JOUR = ESSAIS["5 sans jour de l'année"]["colonnes"]
ESSAIS |= {
    "9 droite seule": {"cible": "droite", "colonnes": []},
    "10 droite puis arbres": {"cible": "droite", "colonnes": _SANS_JOUR},
    "11 droite puis petits arbres": {"cible": "droite", "colonnes": _SANS_JOUR, "reglages": {"num_leaves": 8, "min_child_samples": 100}},
    "12 droite puis peu d'arbres": {"cible": "droite", "colonnes": _SANS_JOUR, "reglages": {"n_estimators": 120}},
}
# Ce qui a changé depuis la semaine d'avant : froid, chaleur, calendrier, matinée.
CHANGEMENTS = ["d_froid", "d_froid_72h", "d_chaud", "d_ferie", "d_pont", "d_vacances", "ecart_matin"]


def fin_apprentissage(mois: dt.date) -> dt.date:
    """R13 : pour prévoir un mois, on apprend jusqu'à trois mois avant. Date exclue : novembre -> 1er septembre."""
    return (pd.Timestamp(mois) - pd.DateOffset(months=2)).date()


def preparer(t: pd.DataFrame) -> pd.DataFrame:
    """Ajoute des colonnes calculées à partir de colonnes déjà permises."""
    t = t.copy()
    t["date_cible"] = pd.to_datetime(t["date_cible"]).dt.date
    # Une semaine après un changement d'heure, « 2 h » n'existe pas : on prend deux semaines avant.
    t["conso_j7"] = t["conso_j7"].fillna(t["conso_j14"])
    t["vacances"] = t[["vacances_a", "vacances_b", "vacances_c"]].astype(float).sum(axis=1)
    par_jour = t.groupby("date_cible")[["ferie", "pont", "vacances"]].first().astype(float)
    for jours, colonnes in ((7, ["ferie", "pont", "vacances"]), (2, ["ferie"])):
        avant = [d - dt.timedelta(days=jours) for d in t["date_cible"]]
        for c in colonnes:
            t[f"{c}_j{jours}"] = par_jour[c].reindex(avant).to_numpy()
    t["ecart_temperature_j7"] = t["temperature"] - t["temperature_j7"]
    t["ecart_matin"] = t["conso_matin_j1"] - t["conso_matin_j8"]
    t["froid"] = (15 - t["temperature"]).clip(lower=0)
    t["froid_72h"] = (15 - t["temperature_72h"]).clip(lower=0)
    par_heure = t.drop_duplicates(["date_cible", "heure"]).set_index(["date_cible", "heure"])["froid_72h"]
    semaine_avant = pd.MultiIndex.from_arrays([[d - dt.timedelta(days=7) for d in t["date_cible"]], t["heure"]])
    t["d_froid_72h"] = t["froid_72h"] - par_heure.reindex(semaine_avant).to_numpy()
    t["d_froid"] = t["froid"] - (15 - t["temperature_j7"]).clip(lower=0)
    t["d_chaud"] = (t["temperature"] - 20).clip(lower=0) - (t["temperature_j7"] - 20).clip(lower=0)
    for c in ("ferie", "pont", "vacances"):
        t[f"d_{c}"] = t[c].astype(float) - t[f"{c}_j7"]
    return t


def droite(appris: pd.DataFrame, a_prevoir: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Règle simple corrigée par une régression linéaire, une par heure de la journée."""
    sorties = [pd.Series(np.nan, index=x.index) for x in (appris, a_prevoir)]
    for h, g in appris.groupby("heure"):
        x, y = g[CHANGEMENTS].fillna(0).to_numpy(float), (g["consommation_mw"] - g["conso_j7"]).to_numpy(float)
        echelle = x.std(axis=0) + 1e-9
        a = np.c_[x / echelle, np.ones(len(x))]
        # Petite pénalité (ridge) : évite des coefficients énormes quand un cas est rare.
        poids = np.linalg.solve(a.T @ a + np.diag([1.0] * len(CHANGEMENTS) + [0.0]), a.T @ y)
        for t, s in zip((appris, a_prevoir), sorties):
            ici = t.index[t["heure"] == h]
            z = np.c_[t.loc[ici, CHANGEMENTS].fillna(0).to_numpy(float) / echelle, np.ones(len(ici))]
            s.loc[ici] = t.loc[ici, "conso_j7"] + z @ poids
    return sorties[0], sorties[1]


def prevoir_mois(t: pd.DataFrame, mois: dt.date, essai: dict) -> pd.Series:
    """Apprend sur le passé permis, puis prévoit les heures du mois présentes dans t."""
    appris = t[(t["date_cible"] < fin_apprentissage(mois)) & t["consommation_mw"].notna() & t["conso_j7"].notna()]
    fin = (pd.Timestamp(mois) + pd.DateOffset(months=1)).date()
    a_prevoir = t[(t["date_cible"] >= mois) & (t["date_cible"] < fin)]
    reglages = REGLAGES | essai.get("reglages", {})
    if essai["cible"] == "droite":
        base, base_prevue = droite(appris, a_prevoir)
    elif essai["cible"] == "ecart":
        base, base_prevue = appris["conso_j7"], a_prevoir["conso_j7"]
    else:
        base, base_prevue = 0, 0
    if not essai["colonnes"]:
        return base_prevue
    modele = lgb.LGBMRegressor(**reglages).fit(appris[essai["colonnes"]].astype(float), appris["consommation_mw"] - base)
    return pd.Series(modele.predict(a_prevoir[essai["colonnes"]].astype(float)), index=a_prevoir.index) + base_prevue


def rejouer(t: pd.DataFrame, mois: list[dt.date], essai: dict, test_final: bool = False) -> pd.Series:
    """Prévoit plusieurs mois de suite. Refuse la période du test final, sauf demande explicite."""
    if not test_final and (max(mois) >= DEBUT_TEST or t.loc[t["consommation_mw"].notna(), "date_cible"].max() >= DEBUT_TEST):
        raise ValueError("Période du test final : interdite pendant le réglage (R14)")
    return pd.concat([prevoir_mois(t, m, essai) for m in mois])


def mesurer(reel: pd.Series, prevu: pd.Series) -> dict:
    ecart = prevu - reel
    return {"erreur_mw": float(ecart.abs().mean()), "erreur_pct": float((ecart.abs() / reel).mean() * 100), "ecart_signe_mw": float(ecart.mean())}


def saison(dates: pd.Series) -> pd.Series:
    return pd.to_datetime(dates).dt.month.isin([11, 12, 1, 2, 3]).map({True: "froide", False: "douce"})


def demi_largeurs(reel: pd.Series, prevu: pd.Series, dates: pd.Series, couverture: float = 0.8) -> dict[str, float]:
    """Fourchette : dans chaque saison, 80 % des erreurs passées étaient plus petites que cette valeur (MW)."""
    return {k: float(v) for k, v in (prevu - reel).abs().groupby(saison(dates)).quantile(couverture).items()}


def corriger_rte(t: pd.DataFrame, mois: list[dt.date]) -> pd.Series:
    """R19 : retire à RTE son écart habituel, par heure, mesuré sur les 12 derniers mois disponibles."""
    morceaux = []
    for m in mois:
        fin = fin_apprentissage(m)
        debut = (pd.Timestamp(fin) - pd.DateOffset(months=12)).date()
        passe = t[(t["date_cible"] >= debut) & (t["date_cible"] < fin)]
        habituel = (passe["prevision_rte_mw"] - passe["consommation_mw"]).groupby(passe["heure"]).mean()
        ici = t[(t["date_cible"] >= m) & (t["date_cible"] < (pd.Timestamp(m) + pd.DateOffset(months=1)).date())]
        morceaux.append(ici["prevision_rte_mw"] - ici["heure"].map(habituel))
    return pd.concat(morceaux)


def empreinte(nom: str) -> str:
    """Signature des réglages d'un essai : elle change si un réglage ou une colonne change."""
    contenu = json.dumps([ESSAIS[nom], REGLAGES, CHANGEMENTS], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(contenu.encode()).hexdigest()[:12]


def tirer_des_semaines(erreur_autre: pd.Series, erreur_modele: pd.Series, dates: pd.Series, tirages: int = 1000) -> dict:
    """R18 : l'avantage résiste-t-il au hasard ? On retire au sort des semaines entières."""
    semaine = pd.to_datetime(dates).dt.to_period("W")
    s = pd.DataFrame({"autre": erreur_autre, "modele": erreur_modele}).groupby(semaine).sum().to_numpy()
    choix = np.random.default_rng(0).integers(0, len(s), (tirages, len(s)))
    totaux = s[choix].sum(axis=1)
    baisse = 100 * (1 - totaux[:, 1] / totaux[:, 0])
    return {"baisse_pct": float(100 * (1 - s[:, 1].sum() / s[:, 0].sum())), "semaines": len(s),
            "intervalle_95": [float(x) for x in np.quantile(baisse, [0.025, 0.975])],
            "part_des_tirages_ou_le_modele_gagne": float((baisse > 0).mean())}
