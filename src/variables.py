"""Gold : pour chaque heure à prévoir, seulement ce qui était connu la veille à 12 h.

Ce module tourne dans Databricks. Il sert deux fois : pour construire la table,
et pour la rejouer en cachant le futur (contrôle de fuite, 04_qualite).
"""
from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

from regles import HEURE_LIMITE_CONSO, NB_VILLES

PARIS = "Europe/Paris"
METEO = {"temperature": "temperature_2m_previous_day2", "ensoleillement": "shortwave_radiation_previous_day2",
         "nuages": "cloud_cover_previous_day2", "vent": "wind_speed_10m_previous_day2"}


def heure_de_paris(t: DataFrame) -> DataFrame:
    local = F.from_utc_timestamp("heure_utc", PARIS)
    return t.withColumn("jour", F.to_date(local)).withColumn("heure", F.hour(local))


def limite_utc(date_cible):
    veille = F.date_sub(date_cible, 1).cast("timestamp")
    return F.to_utc_timestamp(veille + F.expr(f"INTERVAL {HEURE_LIMITE_CONSO} HOURS"), PARIS)


def heures_cibles(jours: DataFrame) -> DataFrame:
    """Toutes les heures réelles de chaque date_cible : 23, 24 ou 25."""
    debut = F.to_utc_timestamp(F.col("date_cible").cast("timestamp"), PARIS)
    fin = F.to_utc_timestamp(F.date_add("date_cible", 1).cast("timestamp"), PARIS) - F.expr("INTERVAL 1 HOUR")
    t = jours.withColumn("heure_utc", F.explode(F.sequence(debut, fin, F.expr("INTERVAL 1 HOUR"))))
    return heure_de_paris(t).drop("jour").withColumn("limite_utc", limite_utc(F.col("date_cible")))


def construire(conso: DataFrame, meteo: DataFrame, calendrier: DataFrame, jours: DataFrame) -> DataFrame:
    """conso : heure_utc, consommation_mw (une ligne par heure). jours : date_cible."""
    cibles = heures_cibles(jours)
    c = heure_de_paris(conso.where("consommation_mw IS NOT NULL")).select("heure_utc", "jour", "heure", "consommation_mw")
    mf = heure_de_paris(
        meteo.groupBy("heure_utc").agg(*[F.when(F.count(col) == NB_VILLES, F.avg(col)).alias(nom) for nom, col in METEO.items()]))
    trois_jours = Window.orderBy(F.col("heure_utc").cast("long")).rangeBetween(-71 * 3600, 0)
    mf = mf.withColumn("temperature_72h", F.avg("temperature").over(trois_jours))

    r = cibles
    for ecart in (2, 7, 14):  # même heure de l'horloge, quelques jours avant
        avant = c.groupBy(F.date_add("jour", ecart).alias("date_cible"), "heure").agg(
            F.avg("consommation_mw").alias(f"conso_j{ecart}"))
        r = r.join(avant, ["date_cible", "heure"], "left")
    for ecart in (2, 7):
        avant = mf.groupBy(F.date_add("jour", ecart).alias("date_cible"), "heure").agg(
            F.avg("temperature").alias(f"temperature_j{ecart}"))
        r = r.join(avant, ["date_cible", "heure"], "left")

    # Matinée de la veille, comparée à celle de la même matinée une semaine avant.
    matin = c.where(F.col("heure") < HEURE_LIMITE_CONSO)
    for ecart in (1, 8):
        r = r.join(matin.groupBy(F.date_add("jour", ecart).alias("date_cible")).agg(
            F.avg("consommation_mw").alias(f"conso_matin_j{ecart}"),
            F.max(F.expr("heure_utc + INTERVAL 1 HOUR")).alias(f"fin_matin_j{ecart}")), "date_cible", "left")
    r = r.withColumnRenamed("fin_matin_j1", "derniere_conso_utc").drop("fin_matin_j8")
    r = r.join(c.groupBy(F.date_add("jour", 2).alias("date_cible")).agg(F.avg("consommation_mw").alias("conso_moyenne_j2")),
               "date_cible", "left")

    r = r.join(mf.drop("jour", "heure"), "heure_utc", "left")
    r = r.join(calendrier.withColumnRenamed("jour", "date_cible"), "date_cible", "left")
    return r
