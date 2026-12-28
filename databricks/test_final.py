# Databricks notebook source
# MAGIC %md
# MAGIC # Test final : novembre 2025 à octobre 2026
# MAGIC À lancer **une seule fois** (R14). Le mode `repetition` fait le même calcul sur la période de réglage,
# MAGIC pour vérifier le programme. Le mode `final` refuse de tourner si un résultat existe déjà.

# COMMAND ----------
# MAGIC %pip install -q lightgbm==4.7.0

# COMMAND ----------
import json
from pathlib import Path

import mlflow
import pandas as pd

from modele import (ESSAIS, FIN_TEST, DEBUT_TEST, MOIS_REGLAGE, MOIS_TEST, corriger_rte, empreinte, mesurer, preparer,
                    rejouer, saison, tirer_des_semaines)

G = "workspace.megawatts_gold"
spark.conf.set("spark.sql.session.timeZone", "UTC")
dbutils.widgets.text("mode", "repetition")
final = dbutils.widgets.get("mode") == "final"
mois = MOIS_TEST if final else MOIS_REGLAGE
suffixe = "" if final else "_repetition"
if not final:
    for table in ("test_final_donnees", "prevision_test"):
        spark.sql(f"DROP TABLE IF EXISTS {G}.{table}_repetition")
if final and spark.catalog.tableExists(f"{G}.prevision_test"):
    raise ValueError("Le test final a déjà été lancé : il ne se relance pas (R14)")
fige = json.loads(Path("modele_fige.json").read_text(encoding="utf-8"))
assert empreinte(fige["essai"]) == fige["empreinte"], "Le modèle ne correspond plus au modèle figé"

# COMMAND ----------
fin = f"DATE'{FIN_TEST}'" if final else f"DATE'{DEBUT_TEST}' - INTERVAL 1 DAY"
donnees = spark.sql(f"""SELECT v.*, r.consommation_mw, r.nature, r.regle_simple_mw, r.prevision_rte_mw FROM {G}.variables_modele v
                        JOIN {G}.reference r USING (heure_utc) WHERE v.date_cible <= {fin}""")
# Les données du test sont gardées telles quelles : RTE peut encore corriger 2026.
# Sans « mode », l'écriture échoue si la table existe déjà.
donnees.write.saveAsTable(f"{G}.test_final_donnees{suffixe}")
donnees = spark.table(f"{G}.test_final_donnees{suffixe}")
t = preparer(donnees.toPandas())
notees = t[(t["date_cible"] >= mois[0]) & t[["consommation_mw", "regle_simple_mw", "prevision_rte_mw"]].notna().all(axis=1)]
reel, dates = notees["consommation_mw"], notees["date_cible"]
p = rejouer(t, mois, ESSAIS[fige["essai"]], test_final=final).reindex(notees.index)
demi = saison(dates).map(fige["demi_largeur_mw"])
methodes = {"modèle": p, "règle simple": notees["regle_simple_mw"], "RTE brut": notees["prevision_rte_mw"],
            "RTE corrigé": corriger_rte(t, mois).reindex(notees.index)}

# COMMAND ----------
erreurs = pd.DataFrame({nom: (v - reel).abs() for nom, v in methodes.items()})
dans = erreurs["modèle"] <= demi
cle_mois = pd.to_datetime(dates).dt.strftime("%Y-%m")
type_jour = pd.Series("jour ouvré", index=notees.index).mask(notees["jour_semaine"] >= 6, "week-end").mask(notees["pont"], "pont").mask(notees["ferie"], "férié")
froid = pd.cut(notees["temperature"], [-30, 2, 8, 15, 20, 50], labels=["moins de 2 °C", "2 à 8 °C", "8 à 15 °C", "15 à 20 °C", "plus de 20 °C"]).astype(str)


def par(groupe):
    m = erreurs.groupby(groupe).mean().round().astype(int)
    m["heures"], m["part_dans_fourchette"] = erreurs.groupby(groupe).size(), dans.groupby(groupe).mean().round(3)
    return {str(k): v for k, v in m.to_dict("index").items()}


jours = erreurs.assign(date=dates.astype(str), ecart_signe=p - reel, temperature=notees["temperature"], temperature_j7=notees["temperature_j7"],
                       type=type_jour, vacances=notees["vacances"]).groupby("date").agg(
    modele=("modèle", "mean"), rte_corrige=("RTE corrigé", "mean"), ecart_signe=("ecart_signe", "mean"), temperature=("temperature", "mean"),
    temperature_j7=("temperature_j7", "mean"), type=("type", "first"), vacances=("vacances", "first"))
r = {
    "mode": "final" if final else "repetition", "debut": str(dates.min()), "fin": str(dates.max()), "heures": len(notees),
    "resultats": {nom: mesurer(reel, v) for nom, v in methodes.items()},
    "reduction_vs_regle_simple": tirer_des_semaines(erreurs["règle simple"], erreurs["modèle"], dates),
    "reduction_vs_rte_corrige": tirer_des_semaines(erreurs["RTE corrigé"], erreurs["modèle"], dates),
    "part_dans_fourchette": float(dans.mean()), "demi_largeur_mw": fige["demi_largeur_mw"],
    "par_mois": par(cle_mois), "par_type_de_jour": par(type_jour), "par_temperature": par(froid), "par_heure": par(notees["heure"]),
    "pires_jours": jours.sort_values("modele", ascending=False).head(10).round(1).reset_index().to_dict("records"),
}

# COMMAND ----------
mlflow.set_tracking_uri("databricks")
mlflow.set_registry_uri("databricks-uc")
mlflow.set_experiment(f"/Users/{spark.sql('SELECT current_user()').first()[0]}/demain-en-megawatts/essais")
with mlflow.start_run(run_name=f"test {r['mode']}"):
    mlflow.log_metrics(r["resultats"]["modèle"] | {"part_dedans": r["part_dans_fourchette"]})
    mlflow.log_dict(r, "resultat.json")
garde = notees[["heure_utc", "date_cible", "heure"]].assign(prevision_mw=p, bas_mw=p - demi, haut_mw=p + demi, rte_corrige_mw=methodes["RTE corrigé"], periode="test")
spark.createDataFrame(garde).write.saveAsTable(f"{G}.prevision_test{suffixe}")
dbutils.notebook.exit(json.dumps(r, ensure_ascii=False))
