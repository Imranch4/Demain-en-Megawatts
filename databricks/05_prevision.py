# Databricks notebook source
# MAGIC %md
# MAGIC # Prévision de demain, avec le modèle figé
# MAGIC Une prévision enregistrée n'est jamais modifiée. Les jours manqués sont calculés après coup
# MAGIC avec les seules informations permises, et marqués `en_retard` (R6).

# COMMAND ----------
# MAGIC %pip install -q lightgbm==4.7.0

# COMMAND ----------
import datetime as dt
import json
from pathlib import Path

import pandas as pd
from pyspark.sql import functions as F

from modele import ESSAIS, empreinte, preparer, prevoir_mois, saison
from regles import CONSO_MAX, CONSO_MIN, PARIS, nb_heures

G = "workspace.megawatts_gold"
DEBUT_SUIVI = dt.date(2026, 12, 29)  # première prévision réelle
spark.conf.set("spark.sql.session.timeZone", "UTC")
fige = json.loads(Path("modele_fige.json").read_text(encoding="utf-8"))
assert empreinte(fige["essai"]) == fige["empreinte"], "Le modèle ne correspond plus au modèle figé"
spark.sql(f"""CREATE TABLE IF NOT EXISTS {G}.prevision (heure_utc TIMESTAMP, date_cible DATE, heure INT, prevision_mw DOUBLE,
              bas_mw DOUBLE, haut_mw DOUBLE, calcule_le TIMESTAMP, en_retard BOOLEAN, modele STRING)""")

# COMMAND ----------
t = preparer(spark.sql(f"""SELECT v.*, r.consommation_mw FROM {G}.variables_modele v JOIN {G}.reference r USING (heure_utc)""").toPandas())
deja = {l.date_cible for l in spark.table(f"{G}.prevision").select("date_cible").distinct().collect()}
dates = sorted(d for d in t["date_cible"].unique() if d >= DEBUT_SUIVI and d not in deja)
maintenant = dt.datetime.now(dt.timezone.utc)
for mois in sorted({d.replace(day=1) for d in dates}):
    p = prevoir_mois(t, mois, ESSAIS[fige["essai"]])
    r = t.loc[p.index, ["heure_utc", "date_cible", "heure"]].assign(prevision_mw=p)
    r = r[r["date_cible"].isin(dates)]
    demi = saison(r["date_cible"]).map(fige["demi_largeur_mw"])
    r = r.assign(bas_mw=r["prevision_mw"] - demi, haut_mw=r["prevision_mw"] + demi)
    # En retard : calculée après 13 h la veille.
    r["en_retard"] = [maintenant > dt.datetime.combine(d - dt.timedelta(days=1), dt.time(13), PARIS) for d in r["date_cible"]]
    attendu = sum(nb_heures(d, d) for d in dates if d.replace(day=1) == mois)
    if len(r) != attendu or not r["prevision_mw"].between(CONSO_MIN, CONSO_MAX).all():
        raise ValueError(f"Prévision incomplète ou impossible : {len(r)} heures sur {attendu}")
    (spark.createDataFrame(r).withColumn("calcule_le", F.current_timestamp()).withColumn("modele", F.lit(fige["empreinte"]))
     .withColumn("heure", F.col("heure").cast("int")).select(*spark.table(f"{G}.prevision").columns)
     .write.mode("append").saveAsTable(f"{G}.prevision"))

# COMMAND ----------
# Suivi : chaque prévision réelle face à la règle simple et à RTE, dès que la consommation est connue.
spark.sql(f"""
CREATE OR REPLACE VIEW {G}.suivi_erreur AS
SELECT p.heure_utc, p.date_cible, p.heure, m.methode, m.prevu_mw, r.consommation_mw AS reel_mw, r.nature,
       m.prevu_mw - r.consommation_mw AS ecart_mw, p.en_retard
FROM {G}.prevision p JOIN {G}.reference r USING (heure_utc)
LATERAL VIEW stack(3, 'modèle', p.prevision_mw, 'règle simple', r.regle_simple_mw, 'RTE brut', r.prevision_rte_mw) m AS methode, prevu_mw""")
derniere = spark.sql(f"""SELECT date_cible, count(*) heures, round(min(prevision_mw)) mini, round(max(prevision_mw)) maxi, max_by(heure, prevision_mw) heure_du_pic,
                         max(en_retard) en_retard FROM {G}.prevision GROUP BY date_cible ORDER BY date_cible DESC LIMIT 1""").first().asDict()
dbutils.notebook.exit(json.dumps({"nouvelles_dates": [str(d) for d in dates], "derniere": derniere}, default=str, ensure_ascii=False))
