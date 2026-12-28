"""Copie les résultats de Gold en fichiers Parquet, lus ensuite par Power BI.

    python src/exporter_power_bi.py

Les fichiers vont dans C:/Users/Public/demain-en-megawatts : le chemin écrit dans le rapport
ne contient aucun nom de personne. Dans Airflow, EXPORT_POWERBI donne le dossier partagé.
"""
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from connexion import client, sql

DOSSIER = Path(os.environ.get("EXPORT_POWERBI") or "C:/Users/Public/demain-en-megawatts")
G = "workspace.megawatts_gold"
METHODES = {"modele": "Notre modèle", "regle_simple": "Règle simple", "rte_brut": "RTE brut", "rte_corrige": "RTE corrigé"}
COMMUN = "periode, date, heure, reel, modele, bas, haut, regle_simple, rte_brut, rte_corrige, temperature, temperature_j7".split(", ")

# Réglage et test : données gardées telles quelles le jour du test. RTE corrigé suit la règle R19.
HISTORIQUE = f"""
WITH p AS (SELECT heure_utc, prevision_mw, bas_mw, haut_mw, 'Réglage' AS periode FROM {G}.prevision_reglage
           UNION ALL SELECT heure_utc, prevision_mw, bas_mw, haut_mw, 'Test final' FROM {G}.prevision_test),
     m AS (SELECT explode(sequence(DATE'2024-11-01', DATE'2026-10-01', INTERVAL 1 MONTH)) AS mois),
     habituel AS (SELECT m.mois, h.heure, avg(h.prevision_rte_mw - h.consommation_mw) AS ecart FROM m JOIN {G}.test_final_donnees h
                  ON h.date_cible < add_months(m.mois, -2) AND h.date_cible >= add_months(m.mois, -14) GROUP BY 1, 2)
SELECT p.periode, d.date_cible, d.heure, d.consommation_mw, p.prevision_mw, p.bas_mw, p.haut_mw, d.regle_simple_mw, d.prevision_rte_mw,
       d.prevision_rte_mw - x.ecart, d.temperature, d.temperature_j7
FROM p JOIN {G}.test_final_donnees d USING (heure_utc) JOIN habituel x ON x.mois = trunc(d.date_cible, 'MM') AND x.heure = d.heure"""
# Suivi réel : les vraies prévisions de chaque jour, notées dès que la consommation est connue.
SUIVI = f"""
SELECT 'Suivi réel', p.date_cible, p.heure, r.consommation_mw, p.prevision_mw, p.bas_mw, p.haut_mw, r.regle_simple_mw, r.prevision_rte_mw,
       CAST(NULL AS DOUBLE), v.temperature, v.temperature_j7
FROM {G}.prevision p JOIN {G}.reference r USING (heure_utc) JOIN {G}.variables_modele v USING (heure_utc)
WHERE r.consommation_mw IS NOT NULL AND r.regle_simple_mw IS NOT NULL AND r.prevision_rte_mw IS NOT NULL"""
DEMAIN = f"""
SELECT p.date_cible, row_number() OVER (ORDER BY p.heure_utc), format_string('%02dh', p.heure), p.prevision_mw, p.bas_mw, p.haut_mw,
       r.prevision_rte_mw, r.regle_simple_mw, v.temperature, p.en_retard, from_utc_timestamp(p.calcule_le, 'Europe/Paris')
FROM {G}.prevision p JOIN {G}.reference r USING (heure_utc) JOIN {G}.variables_modele v USING (heure_utc)
WHERE p.date_cible = (SELECT max(date_cible) FROM {G}.prevision)"""
JOURS = f"""
SELECT j.jour, date_format(j.jour, 'yyyy-MM'), j.type_jour, a.type_jour,
       CASE int(j.vacances_a) + int(j.vacances_b) + int(j.vacances_c) WHEN 0 THEN 'Non' WHEN 3 THEN 'Oui' ELSE 'Une partie' END
FROM {G}.dim_date j JOIN {G}.dim_date a ON a.jour = date_sub(j.jour, 7) WHERE j.jour >= DATE'2024-11-01'"""


def table(w, requete: str, colonnes: list[str], textes: set[str], dates: set[str]) -> pd.DataFrame:
    df = pd.DataFrame(sql(w, f"SELECT * FROM ({requete})"), columns=colonnes)
    for c in df:
        if c in dates:
            df[c] = pd.to_datetime(df[c]).dt.date
        elif c not in textes:
            df[c] = pd.to_numeric(df[c])
    return df


def classe_temperature(t: pd.Series) -> pd.DataFrame:
    noms = ["Moins de 2 °C", "2 à 8 °C", "8 à 15 °C", "15 à 20 °C", "Plus de 20 °C"]
    classes = pd.cut(t, [-60, 2, 8, 15, 20, 60], labels=noms)
    return pd.DataFrame({"temperature_classe": classes.astype(str), "temperature_ordre": classes.cat.codes + 1})


def erreurs(large: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par heure et par méthode."""
    base = pd.concat([large, classe_temperature(large["temperature"])], axis=1)
    blocs = []
    for cle, nom in METHODES.items():
        b = base[base[cle].notna()]
        ecart = b[cle] - b["reel"]
        dedans = b["reel"].between(b["bas"], b["haut"]).astype(float) if cle == "modele" else float("nan")
        blocs.append(b[["periode", "date", "heure", "temperature_classe", "temperature_ordre"]].assign(
            methode=nom, erreur=ecart.abs(), ecart=ecart, erreur_pct=ecart.abs() / b["reel"], dans_fourchette=dedans))
    return pd.concat(blocs, ignore_index=True)


def journees(large: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par jour, classée de la pire à la meilleure dans chaque période."""
    t = large.assign(ecart=large["modele"] - large["reel"], rte=(large["rte_corrige"] - large["reel"]).abs())
    t["erreur"] = t["ecart"].abs()
    j = t.groupby(["periode", "date"], as_index=False)[["erreur", "ecart", "rte", "temperature", "temperature_j7"]].mean()
    j["rang"] = j.groupby("periode")["erreur"].rank(ascending=False, method="first").astype(int)
    j["sens"] = (j["ecart"] > 0).map({True: "Trop haut", False: "Trop bas"})
    return j


def main() -> None:
    w = client()
    w.current_user.me()  # une seule connexion avant de travailler en parallèle
    demandes = [(f"{HISTORIQUE} UNION ALL {SUIVI}", COMMUN, {"periode"}, {"date"}),
                (DEMAIN, ["date", "ordre", "heure", "prevision", "bas", "haut", "rte", "semaine_avant", "temperature", "en_retard", "calcule_le"],
                 {"heure", "en_retard", "calcule_le"}, {"date"}),
                (JOURS, ["date", "mois", "type_jour", "type_jour_j7", "vacances"], {"mois", "type_jour", "type_jour_j7", "vacances"}, {"date"})]
    with ThreadPoolExecutor(3) as equipe:
        large, demain, jours = equipe.map(lambda d: table(w, *d), demandes)
    demain["en_retard"] = demain["en_retard"].map({"true": "En retard", "false": "À l'heure"})
    demain["calcule_le"] = pd.to_datetime(demain["calcule_le"]).dt.strftime("%d/%m/%Y à %H:%M")
    assert len(demain) in (23, 24, 25), "La prévision de demain est incomplète"
    tables = {
        "erreurs": erreurs(large), "journees": journees(large), "demain": demain, "jours": jours,
        "heures": pd.DataFrame({"heure": range(24), "libelle": [f"{h:02d}h" for h in range(24)]}),
        "methodes": pd.DataFrame({"methode": list(METHODES.values()), "ordre": range(1, 5)}),
        "periodes": pd.DataFrame({"periode": ["Réglage", "Test final", "Suivi réel"], "ordre": [1, 2, 3]}),
    }
    DOSSIER.mkdir(parents=True, exist_ok=True)
    for nom, df in tables.items():
        df.to_parquet(DOSSIER / f"{nom}.parquet", index=False)
        print(f"{nom:10}{len(df):7} lignes")


if __name__ == "__main__":
    main()
