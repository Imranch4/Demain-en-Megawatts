"""Refait Silver et Gold avec pandas, depuis les fichiers d'origine, et compare avec Databricks.

Ce calcul n'utilise ni Spark ni le code du traitement.
Usage : python outils/verifier_silver.py
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))
from connexion import client, sql  # noqa: E402

BRUT = RACINE / "data" / "raw"
SORTIE = RACINE / "docs" / "resultats" / "06_controle_donnees.json"
PARIS = "Europe/Paris"
S, G = "workspace.megawatts_silver", "workspace.megawatts_gold"
NATURES = {"Données temps réel": "temps_reel", "Données consolidées": "consolide", "Données définitives": "definitif"}


def conso_attendue() -> pd.DataFrame:
    archives = sorted((BRUT / "archive_temps_reel").glob("*.csv"))
    t = pd.concat([pd.read_csv(f, sep=";", encoding="utf-8-sig") for f in [BRUT / "eco2mix-national-cons-def.csv", *archives]])
    # On repart de l'heure écrite par RTE, pas de l'instant UTC : les heures fausses ou ambiguës sont écartées.
    t["utc"] = pd.to_datetime(t["date"] + " " + t["heure"]).dt.tz_localize(PARIS, ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")
    t = t[t["utc"].notna() & t["utc"].dt.minute.isin([0, 30])].drop_duplicates(["nature", "utc"], keep="last")
    g = t.assign(nature=t["nature"].map(NATURES), heure_utc=t["utc"].dt.floor("h")).groupby(["nature", "heure_utc"])[["consommation", "prevision_j1"]]
    return g.mean().where(g.count() == 2)


def gold_attendu(conso: pd.DataFrame) -> pd.DataFrame:
    c = conso["consommation"].unstack("nature")
    serie = c["definitif"].fillna(c["consolide"]).fillna(c["temps_reel"])
    lignes = [json.loads(l) for f in sorted((BRUT / "meteo").glob("*.jsonl")) for l in f.read_text(encoding="utf-8").splitlines()]
    m = pd.concat([pd.Series(x["hourly"]["temperature_2m_previous_day2"], index=pd.to_datetime(x["hourly"]["time"], utc=True), dtype=float)
                   .rename_axis("utc").to_frame(x["ville"]).stack() for x in lignes]).groupby("utc").mean()

    def horloge_avant(s: pd.Series, index: pd.DatetimeIndex, jours: int) -> list:
        # À l'heure d'hiver, l'horloge affiche deux fois 2 h : on prend la moyenne des deux.
        par_horloge = s.groupby(s.index.tz_convert(PARIS).tz_localize(None)).mean()
        return par_horloge.reindex(index.tz_convert(PARIS).tz_localize(None) - pd.Timedelta(days=jours)).to_list()

    fin = pd.Timestamp(sql(client(), f"SELECT max(date_cible) FROM {G}.variables_modele")[0][0])
    i = pd.date_range(pd.Timestamp("2024-01-22", tz=PARIS), (fin + pd.Timedelta(days=1)).tz_localize(PARIS), freq="h", inclusive="left").tz_convert("UTC")
    local = serie.index.tz_convert(PARIS)
    matin = serie[local.hour < 11].groupby(local[local.hour < 11].date).mean()
    veille = pd.Index((i.tz_convert(PARIS).tz_localize(None).normalize() - pd.Timedelta(days=1)).date)
    return pd.DataFrame({
        "conso_j2": horloge_avant(serie, i, 2), "conso_j7": horloge_avant(serie, i, 7), "conso_j14": horloge_avant(serie, i, 14),
        "conso_matin_j1": matin.reindex(veille).to_list(), "temperature": m.reindex(i).to_list(),
        "temperature_j7": horloge_avant(m, i, 7), "temperature_72h": m.sort_index().rolling("72h").mean().reindex(i).to_list(),
        "consommation_mw": serie.reindex(i).to_list()}, index=i)


def lire(requete: str, cles: list[str], colonnes: list[str]) -> pd.DataFrame:
    t = pd.DataFrame(sql(client(), requete), columns=cles + colonnes)
    t["heure_utc"] = pd.to_datetime(t["heure_utc"], utc=True)
    return t.set_index(cles)[colonnes].astype(float).sort_index()


def comparer(attendu: pd.DataFrame, obtenu: pd.DataFrame) -> dict:
    r = {"lignes_en_trop_ou_en_moins": len(attendu.index.symmetric_difference(obtenu.index))}
    a, o = attendu.sort_index().align(obtenu, join="inner", axis=0)
    for col in attendu:
        egal = (a[col] - o[col]).abs().lt(1e-3) | (a[col].isna() & o[col].isna())
        r[col] = {"valeurs_comparees": int(a[col].notna().sum()), "differences": int((~egal).sum())}
    return r


def main() -> int:
    conso = conso_attendue()
    with ThreadPoolExecutor(3) as e:
        attendu = e.submit(gold_attendu, conso)
        silver = e.submit(lire, f"SELECT nature, heure_utc, consommation_mw, prevision_rte_mw FROM {S}.consommation_heure", ["nature", "heure_utc"], ["consommation", "prevision_j1"])
        cols = ["conso_j2", "conso_j7", "conso_j14", "conso_matin_j1", "temperature", "temperature_j7", "temperature_72h", "consommation_mw"]
        gold = e.submit(lire, f"SELECT heure_utc, {', '.join(cols)} FROM {G}.variables_modele JOIN {G}.reference USING (heure_utc)", ["heure_utc"], cols)
        r = {"silver.consommation_heure": comparer(conso, silver.result()), "gold.variables_modele": comparer(attendu.result(), gold.result())}
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(SORTIE.read_text(encoding="utf-8"))
    ecarts = sum(v if isinstance(v, int) else v["differences"] for t in r.values() for v in t.values())
    print("Écarts :", ecarts)
    return 1 if ecarts else 0


if __name__ == "__main__":
    raise SystemExit(main())
