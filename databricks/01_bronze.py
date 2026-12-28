# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze : copie fidèle des fichiers
# MAGIC Aucune correction ici. Chaque ligne garde le nom de son fichier et sa date de dépôt.
# MAGIC Les tables sont refaites en entier à chaque lancement : relancer ne crée pas de doublon.

# COMMAND ----------
import json

from pyspark.sql import functions as F

VOLUME = "/Volumes/workspace/megawatts_bronze/fichiers"
B = "workspace.megawatts_bronze"
ORIGINE = [F.col("_metadata.file_name").alias("fichier"), F.col("_metadata.file_modification_time").alias("depose_le")]


def csv(chemin: str, colonnes: str, separateur: str):
    schema = ", ".join(f"{c} string" for c in colonnes.split())
    return spark.read.csv(f"{VOLUME}/{chemin}", sep=separateur, header=True, schema=schema).select("*", *ORIGINE)


tables = {
    "eco2mix": csv("eco2mix", "date heure date_heure nature consommation prevision_j1 prevision_j", ";"),
    "jours_feries": csv("jours_feries.csv", "date annee zone nom_jour_ferie", ","),
    "vacances": csv("vacances_scolaires.csv", "description population start_date end_date location zones annee_scolaire", ";"),
}

# COMMAND ----------
# La météo arrive en listes (une ligne = une ville et une année) : on fait une ligne par heure.
brut = spark.read.json(f"{VOLUME}/meteo").select("ville", "hourly", *ORIGINE)
colonnes = brut.schema["hourly"].dataType.names
tables["meteo"] = (brut.withColumn("h", F.explode(F.arrays_zip(*[F.col(f"hourly.{c}").alias(c) for c in colonnes])))
                   .select("ville", *[F.col(f"h.{c}").alias(c) for c in colonnes], "fichier", "depose_le"))

# COMMAND ----------
for nom, table in tables.items():
    table.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{B}.{nom}")
dbutils.notebook.exit(json.dumps({nom: spark.table(f"{B}.{nom}").count() for nom in tables}))
