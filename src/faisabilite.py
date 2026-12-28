"""Mesure la qualité des données téléchargées et écrit docs/resultats/02_faisabilite.json.

Usage : python src/faisabilite.py   (après src/telecharger_donnees.py)
La règle simple et RTE sont comparés sur 2024 seulement : les années suivantes
restent réservées à l'évaluation du modèle. L'erreur de RTE est aussi mesurée
sur le temps réel, pour comprendre l'écart entre les deux façons de compter.
"""
import json
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
BRUT = RACINE / "data" / "raw"
SORTIE = RACINE / "docs" / "resultats" / "02_faisabilite.json"
PARIS = "Europe/Paris"


def lire_eco2mix(jeu: str) -> pd.DataFrame:
    t = pd.read_csv(BRUT / f"eco2mix-national-{jeu}.csv", sep=";", encoding="utf-8-sig")
    t["instant"] = pd.to_datetime(t["date_heure"], utc=True)
    return t


def trous(instants: pd.Series, pas: str) -> list[str]:
    """Instants attendus entre le premier et le dernier, mais absents."""
    attendus = pd.date_range(instants.min(), instants.max(), freq=pas)
    return [str(i) for i in attendus.difference(pd.DatetimeIndex(instants))]


def changements_d_heure(t: pd.DataFrame) -> dict[str, dict]:
    """Pour chaque jour de 23 ou 25 heures : durée réelle et contenu du fichier."""
    r = {}
    for jour, lignes in t.groupby("date"):
        debut = pd.Timestamp(jour, tz=PARIS)
        duree = (debut + pd.DateOffset(days=1) - debut) / pd.Timedelta(hours=1)
        if duree != 24:
            r[jour] = {"heures_reelles": duree, "heures_dans_le_fichier": len(lignes) / 4,
                       "heures_differentes": lignes["instant"].nunique() / 4}
    return r


def horaire(t: pd.DataFrame) -> pd.DataFrame:
    """Moyenne par heure, seulement si les deux demi-heures sont présentes."""
    demi = t[t["instant"].dt.minute.isin([0, 30])].set_index("instant")[["consommation", "prevision_j1"]]
    groupes = demi.resample("1h")
    return groupes.mean().where(groupes.count() == 2)


def meme_heure_semaine_avant(serie: pd.Series) -> pd.Series:
    """Valeur à la même heure de l'horloge française, 7 jours avant."""
    local = serie.tz_convert(PARIS)
    avant = (local.index.tz_localize(None) - pd.Timedelta(days=7)).tz_localize(
        PARIS, ambiguous="NaT", nonexistent="NaT")
    return pd.Series(local.reindex(avant).to_numpy(), index=serie.index)


def erreur(reel: pd.Series, prevu: pd.Series) -> dict:
    t = pd.DataFrame({"reel": reel, "prevu": prevu}).dropna()
    ecart = (t["prevu"] - t["reel"]).abs()
    return {"heures": len(t), "ecart_moyen_signe_mw": round(float((t["prevu"] - t["reel"]).mean())),
            "erreur_moyenne_mw": round(float(ecart.mean())),
            "erreur_moyenne_pct": round(float((ecart / t["reel"]).mean() * 100), 2)}


def lire_meteo() -> pd.DataFrame:
    lignes = [l for f in sorted((BRUT / "meteo").glob("*.jsonl")) for l in f.read_text(encoding="utf-8").splitlines()]
    return pd.concat([pd.DataFrame(x["hourly"]).assign(ville=x["ville"]) for x in map(json.loads, lignes)])


def main() -> None:
    cons, tr = lire_eco2mix("cons-def"), lire_eco2mix("tr")
    r = {}
    for nom, t, pas_reel in (("consolide", cons, [0, 30]), ("temps_reel", tr, [0, 15, 30, 45])):
        dernier_reel = t.loc[t["consommation"].notna(), "instant"].max()
        attendu = t[t["instant"].dt.minute.isin(pas_reel) & (t["instant"] <= dernier_reel)]
        r[nom] = {
            "lignes": len(t), "debut": str(t["instant"].min()), "fin": str(t["instant"].max()),
            "derniere_consommation": str(dernier_reel),
            "doublons": int(t["instant"].duplicated().sum()),
            "quarts_d_heure_absents": trous(t["instant"], "15min"),
            "consommation_vide": attendu.loc[attendu["consommation"].isna(), "date_heure"].tolist(),
            "prevision_j1_vide": int(t["prevision_j1"].isna().sum()),
            "consommation_min_max": [int(t["consommation"].min()), int(t["consommation"].max())],
            "prevision_j1_min_max": [int(t["prevision_j1"].min()), int(t["prevision_j1"].max())],
            "changements_d_heure": changements_d_heure(t),
        }

    h = horaire(cons)
    h["semaine_avant"] = meme_heure_semaine_avant(h["consommation"])
    an = h[h.index.tz_convert(PARIS).year == 2024]
    r["erreurs_2024"] = {"regle_simple": erreur(an["consommation"], an["semaine_avant"]),
                         "rte_veille": erreur(an["consommation"], an["prevision_j1"])}
    direct = horaire(tr)
    r["rte_veille_temps_reel"] = erreur(direct["consommation"], direct["prevision_j1"])

    m = lire_meteo()
    m["instant"] = pd.to_datetime(m["time"], utc=True)
    passe = m[m["instant"] < pd.Timestamp.now(tz="UTC").floor("D")]
    r["meteo"] = {"villes": m["ville"].nunique(), "lignes": len(m), "doublons": int(m.duplicated(["ville", "instant"]).sum())}
    for c in [c for c in m if c.startswith("temperature")]:
        vides = passe[passe[c].isna()]
        r["meteo"][c] = {
            "vides": len(vides), "premiere_valeur": str(passe.loc[passe[c].notna(), "instant"].min()),
            "vides_par_mois": {k: int(v) for k, v in vides["instant"].dt.strftime("%Y-%m").value_counts().sort_index().items()},
        }
    m24 = passe[passe["instant"].dt.year == 2024]
    for jours in (1, 2):
        ecart = (m24[f"temperature_2m_previous_day{jours}"] - m24["temperature_2m"]).abs()
        r["meteo"][f"ecart_moyen_degres_{24 * jours}h_2024"] = round(float(ecart.mean()), 2)

    f = pd.read_csv(BRUT / "jours_feries.csv")
    r["jours_feries"] = {str(a): int(n) for a, n in f["annee"].value_counts().sort_index().items() if 2024 <= a <= 2028}
    v = pd.read_csv(BRUT / "vacances_scolaires.csv", sep=";", encoding="utf-8-sig")
    v = v[v["zones"].isin(["Zone A", "Zone B", "Zone C"]) & v["population"].isin(["-", "Élèves"])]
    r["vacances"] = {str(a): g.groupby("zones")["description"].nunique().to_dict()
                     for a, g in v.groupby("annee_scolaire") if a >= "2023"}

    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(SORTIE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
