# Databricks notebook source
# MAGIC %md
# MAGIC # Silver : données nettoyées
# MAGIC Règles R4 et R7 à R10 du cahier des charges. Une ligne écartée va dans `rejet`, avec la raison.

# COMMAND ----------
import json

from pyspark.sql import Window
from pyspark.sql import functions as F

from regles import CONSO_MAX, CONSO_MIN, DEBUT_HISTORIQUE

B, S = "workspace.megawatts_bronze", "workspace.megawatts_silver"
PARIS = "Europe/Paris"
spark.conf.set("spark.sql.session.timeZone", "UTC")


def ecrire(table, nom):
    table.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{S}.{nom}")


def horloge(instant):
    return F.date_format(F.from_utc_timestamp(instant, PARIS), "yyyy-MM-dd HH:mm")


# COMMAND ----------
# 1. Consommation : repérer les lignes à écarter.
UNE_HEURE = F.expr("INTERVAL 1 HOUR")
i = F.col("instant")
conso = F.col("consommation_mw")
nature = (F.when(F.col("nature").contains("temps réel"), "temps_reel").when(F.col("nature").contains("consolid"), "consolide")
          .when(F.col("nature").contains("définitiv"), "definitif"))
lignes = (spark.table(f"{B}.eco2mix")
          .withColumn("instant", F.expr("try_to_timestamp(date_heure)")).withColumn("nature", nature)
          .withColumn("consommation_mw", F.expr("try_cast(consommation AS double)"))
          .withColumn("prevision_rte_mw", F.expr("try_cast(prevision_j1 AS double)"))
          .withColumn("raison", F.when(i.isNull() | F.col("nature").isNull(), "illisible")
                      .when(horloge(i) != F.concat_ws(" ", "date", "heure"), "heure qui n'existe pas (heure d'été)")
                      .when((horloge(i) == horloge(i - UNE_HEURE)) | (horloge(i) == horloge(i + UNE_HEURE)), "heure ambiguë (heure d'hiver)")
                      .when(~conso.between(CONSO_MIN, CONSO_MAX), "consommation impossible")))
rejet = (lignes.where("raison IS NOT NULL")
         .select("raison", "nature", "date", "heure", "date_heure", "consommation", "prevision_j1").distinct())
ecrire(rejet, "rejet")

# COMMAND ----------
# 2. Un instant peut être dans plusieurs copies du temps réel : on garde la plus récente.
recent = Window.partitionBy("nature", "instant").orderBy(F.desc("fichier"))
points = (lignes.where("raison IS NULL AND minute(instant) IN (0, 30)")
          .withColumn("rang", F.row_number().over(recent)).where("rang = 1"))


def moyenne(colonne):  # R7 : les deux demi-heures, sinon vide
    return F.when(F.count(colonne) == 2, F.avg(colonne)).alias(colonne)


ecrire(points.groupBy("nature", F.date_trunc("hour", "instant").alias("heure_utc"))
       .agg(moyenne("consommation_mw"), moyenne("prevision_rte_mw")), "consommation_heure")

# COMMAND ----------
# 3. Météo : une ligne par ville et par heure.
meteo = spark.table(f"{B}.meteo")
mesures = [c for c in meteo.columns if c not in ("ville", "time", "fichier", "depose_le")]
ecrire(meteo.select("ville", F.to_timestamp("time", "yyyy-MM-dd'T'HH:mm").alias("heure_utc"),
                    *[F.col(c).cast("double").alias(c) for c in mesures]), "meteo_heure")

# COMMAND ----------
# 4. Calendrier : une ligne par jour, jusqu'à la fin de l'année prochaine.
jours = spark.sql(f"""SELECT explode(sequence(DATE'{DEBUT_HISTORIQUE}', make_date(year(current_date()) + 1, 12, 31))) AS jour""")
feries = spark.table(f"{B}.jours_feries").select(F.to_date("date").alias("jour"), F.lit(True).alias("ferie"))


def ferie_decale(n):
    return feries.select(F.date_add("jour", n).alias("jour"), F.lit(True).alias(f"f{n + 1}"))


# La date de fin du fichier est le jour de la reprise : ce n'est plus un jour de vacances.
vacances = (spark.table(f"{B}.vacances").where("zones IN ('Zone A', 'Zone B', 'Zone C') AND population IN ('-', 'Élèves')")
            .select(F.lower(F.substring("zones", 6, 1)).alias("zone"),
                    F.to_date(F.from_utc_timestamp(F.to_timestamp("start_date"), PARIS)).alias("debut"),
                    F.date_sub(F.to_date(F.from_utc_timestamp(F.to_timestamp("end_date"), PARIS)), 1).alias("fin"))
            .where("debut <= fin").select("zone", F.explode(F.sequence("debut", "fin")).alias("jour")).distinct()
            .groupBy("jour").pivot("zone", ["a", "b", "c"]).agg(F.lit(True)))
for z in "abc":
    vacances = vacances.withColumnRenamed(z, f"vacances_{z}")
cal = (jours.join(feries.distinct(), "jour", "left").join(ferie_decale(1), "jour", "left").join(ferie_decale(-1), "jour", "left")
       .join(vacances, "jour", "left").na.fill(False)
       .withColumn("jour_semaine", F.weekday("jour") + 1).withColumn("jour_annee", F.dayofyear("jour"))
       .withColumnRenamed("f2", "lendemain_ferie").withColumnRenamed("f0", "veille_ferie")
       .withColumn("pont", ~F.col("ferie") & ((F.col("lendemain_ferie") & (F.col("jour_semaine") == 5))
                                              | (F.col("veille_ferie") & (F.col("jour_semaine") == 1)))))
ecrire(cal, "calendrier_jour")

# COMMAND ----------
bilan = {t: spark.table(f"{S}.{t}").count() for t in ("consommation_heure", "meteo_heure", "calendrier_jour")}
bilan["rejets"] = {l.raison: l["count"] for l in spark.table(f"{S}.rejet").groupBy("raison").count().collect()}
dbutils.notebook.exit(json.dumps(bilan, ensure_ascii=False))
