# Databricks notebook source
# MAGIC %md
# MAGIC # Réglage du modèle : novembre 2024 à octobre 2025
# MAGIC Lancé à la main, pas dans la chaîne quotidienne. Les données du test final ne sont même pas lues.

# COMMAND ----------
# MAGIC %pip install -q lightgbm==4.7.0

# COMMAND ----------
import json

import mlflow
import pandas as pd

from modele import DEBUT_TEST, ESSAIS, MOIS_REGLAGE, REGLAGES, corriger_rte, demi_largeurs, mesurer, preparer, rejouer, saison

G = "workspace.megawatts_gold"
spark.conf.set("spark.sql.session.timeZone", "UTC")
t = preparer(spark.sql(f"""SELECT v.*, r.consommation_mw, r.regle_simple_mw, r.prevision_rte_mw FROM {G}.variables_modele v
                           JOIN {G}.reference r USING (heure_utc) WHERE v.date_cible < DATE'{DEBUT_TEST}'""").toPandas())
mlflow.set_tracking_uri("databricks")
mlflow.set_registry_uri("databricks-uc")
moi = spark.sql("SELECT current_user()").first()[0]
mlflow.set_experiment(f"/Users/{moi}/demain-en-megawatts/essais")

# COMMAND ----------
# R17 : toutes les méthodes sont notées sur les mêmes heures.
notees = t[(t["date_cible"] >= MOIS_REGLAGE[0]) & t[["consommation_mw", "regle_simple_mw", "prevision_rte_mw"]].notna().all(axis=1)]
reel = notees["consommation_mw"]
resultats = {"règle simple": mesurer(reel, notees["regle_simple_mw"]), "RTE brut": mesurer(reel, notees["prevision_rte_mw"]),
             "RTE corrigé": mesurer(reel, corriger_rte(t, MOIS_REGLAGE).reindex(notees.index))}
with mlflow.start_run(run_name="0 règle simple"):
    mlflow.log_metrics(resultats["règle simple"])
previsions = {}
for nom, essai in ESSAIS.items():
    previsions[nom] = rejouer(t, MOIS_REGLAGE, essai)
    resultats[nom] = mesurer(reel, previsions[nom].reindex(notees.index))
    with mlflow.start_run(run_name=nom):
        mlflow.log_params(REGLAGES | essai.get("reglages", {}) | {"cible": essai["cible"], "nb_colonnes": len(essai["colonnes"])})
        mlflow.log_dict(essai, "essai.json")
        mlflow.log_metrics(resultats[nom])

# COMMAND ----------
# Le meilleur essai, puis sa fourchette à 80 % : une largeur par saison, d'après ses erreurs.
choisi = min(ESSAIS, key=lambda n: resultats[n]["erreur_mw"])
p = previsions[choisi].reindex(notees.index)
mois, saisons = pd.to_datetime(notees["date_cible"]).dt.to_period("M"), saison(notees["date_cible"])
# Pour juger la fourchette honnêtement : chaque mois est noté avec une largeur calculée sur les autres.
dedans = {}
for m in mois.unique():
    ici = mois == m
    k = demi_largeurs(reel[~ici], p[~ici], notees.loc[~ici, "date_cible"])
    dedans[str(m)] = (p - reel)[ici].abs() <= saisons[ici].map(k)
largeurs = demi_largeurs(reel, p, notees["date_cible"])
fourchette = {"part_dedans": float(pd.concat(list(dedans.values())).mean()), "demi_largeur_mw": largeurs,
              "part_dedans_par_mois": {m: round(float(d.mean()), 3) for m, d in dedans.items()}}
par_mois = {str(m): {"modele": round(float((p - reel)[mois == m].abs().mean())), "regle_simple": round(float((notees["regle_simple_mw"] - reel)[mois == m].abs().mean())),
                     "rte_brut": round(float((notees["prevision_rte_mw"] - reel)[mois == m].abs().mean()))} for m in mois.unique()}
with mlflow.start_run(run_name=f"choisi : {choisi}"):
    mlflow.log_metrics({"part_dedans": fourchette["part_dedans"]} | resultats[choisi])

# COMMAND ----------
# Gardé pour Power BI et pour l'étape 9.
garde = notees[["heure_utc", "date_cible", "heure"]].assign(prevision_mw=p, bas_mw=p - saisons.map(largeurs), haut_mw=p + saisons.map(largeurs), periode="reglage")
spark.createDataFrame(garde).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{G}.prevision_reglage")
dbutils.notebook.exit(json.dumps({"heures": len(notees), "resultats": resultats, "choisi": choisi, "fourchette": fourchette, "par_mois": par_mois}, ensure_ascii=False))
