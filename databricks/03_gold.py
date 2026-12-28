# Databricks notebook source
# MAGIC %md
# MAGIC # Gold : prêt à analyser
# MAGIC - `reference` : ce qui s'est passé, la règle simple et la prévision de RTE.
# MAGIC - `variables_modele` : ce que le modèle a le droit de savoir. La prévision de RTE n'y est pas (R5).

# COMMAND ----------
import datetime as dt
import json

from pyspark.sql import functions as F

import regles
from variables import construire, heure_de_paris

S, G = "workspace.megawatts_silver", "workspace.megawatts_gold"
spark.conf.set("spark.sql.session.timeZone", "UTC")


def ecrire(table, nom):
    table.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{G}.{nom}")


# COMMAND ----------
# 1. Une seule valeur par heure : définitif, sinon consolidé, sinon temps réel.
spark.sql(f"""
CREATE OR REPLACE TABLE {G}.consommation AS
SELECT heure_utc,
       max_by(consommation_mw, rang) FILTER (WHERE consommation_mw IS NOT NULL) AS consommation_mw,
       max_by(nature, rang) FILTER (WHERE consommation_mw IS NOT NULL) AS nature,
       max_by(prevision_rte_mw, rang) FILTER (WHERE prevision_rte_mw IS NOT NULL) AS prevision_rte_mw
FROM (SELECT *, CASE nature WHEN 'definitif' THEN 3 WHEN 'consolide' THEN 2 ELSE 1 END AS rang FROM {S}.consommation_heure)
GROUP BY heure_utc""")

# COMMAND ----------
# 2. Les variables du modèle, jusqu'à la prochaine date à prévoir.
derniere = regles.date_a_prevoir(dt.datetime.now(dt.timezone.utc))
jours = spark.sql(f"SELECT explode(sequence(DATE'{regles.DEBUT_APPRENTISSAGE}', DATE'{derniere}')) AS date_cible")
conso = spark.table(f"{G}.consommation")
ecrire(construire(conso, spark.table(f"{S}.meteo_heure"), spark.table(f"{S}.calendrier_jour"), jours), "variables_modele")

# COMMAND ----------
# 3. La référence : réel, règle simple (R15) et RTE, sur les mêmes heures.
spark.sql(f"""
CREATE OR REPLACE TABLE {G}.reference AS
SELECT v.heure_utc, v.date_cible, v.heure, c.consommation_mw, c.nature, v.conso_j7 AS regle_simple_mw, c.prevision_rte_mw
FROM {G}.variables_modele v LEFT JOIN {G}.consommation c USING (heure_utc)""")

# 4. Les listes pour Power BI.
ecrire(spark.table(f"{S}.calendrier_jour")
       .withColumn("annee", F.year("jour")).withColumn("mois", F.month("jour"))
       .withColumn("type_jour", F.when(F.col("ferie"), "Férié").when(F.col("pont"), "Pont")
                   .when(F.col("jour_semaine") >= 6, "Week-end").otherwise("Jour ouvré")), "dim_date")
ecrire(spark.range(24).select(F.col("id").cast("int").alias("heure"), F.format_string("%02d h", "id").alias("libelle")), "dim_heure")

dbutils.notebook.exit(json.dumps({"derniere_date_a_prevoir": str(derniere),
                                  **{t: spark.table(f"{G}.{t}").count() for t in ("consommation", "variables_modele", "reference", "dim_date")}}))
