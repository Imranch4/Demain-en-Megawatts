# Databricks notebook source
# MAGIC %md
# MAGIC # Contrôles de qualité
# MAGIC Chaque contrôle compte des anomalies. Au-dessus du seuil, le traitement s'arrête.
# MAGIC Le notebook abîme ensuite des copies des données exprès, pour prouver que les contrôles réagissent.

# COMMAND ----------
import datetime as dt
import json

from pyspark.sql import functions as F

import regles
from variables import METEO, construire, heure_de_paris

S, G = "workspace.megawatts_silver", "workspace.megawatts_gold"
spark.conf.set("spark.sql.session.timeZone", "UTC")
conso, variables = spark.table(f"{G}.consommation"), spark.table(f"{G}.variables_modele")
meteo, calendrier = spark.table(f"{S}.meteo_heure"), spark.table(f"{S}.calendrier_jour")
derniere = regles.date_a_prevoir(dt.datetime.now(dt.timezone.utc))
limite = regles.limite_conso(derniere).strftime("%Y-%m-%d %H:%M:%S")
nb_attendu = regles.nb_heures(regles.DEBUT_APPRENTISSAGE, derniere)

# COMMAND ----------
# Le rejeu : on efface le futur, on recalcule, et on doit retrouver exactement la même ligne.
DATES_REJEU = [dt.date(2024, 4, 1), dt.date(2024, 10, 28), dt.date(2025, 1, 2), dt.date(2025, 7, 15), derniere]


def rejouer(date):
    limite_j = regles.limite_conso(date).strftime("%Y-%m-%d %H:%M:%S")
    passe = conso.where(f"heure_utc + INTERVAL 1 HOUR <= TIMESTAMP'{limite_j}'")
    # Une météo « prévue 48 h avant » est connue si l'heure visée est à moins de 48 h.
    ciel = meteo.where(f"heure_utc <= TIMESTAMP'{limite_j}' + INTERVAL 48 HOURS")
    return construire(passe, ciel, calendrier, spark.createDataFrame([(date,)], "date_cible date"))


rejeu = None
for d in DATES_REJEU:
    rejeu = rejouer(d) if rejeu is None else rejeu.unionByName(rejouer(d))


def differences(v):
    # Arrondi à 6 décimales : l'ordre des additions change les toutes dernières.
    def net(t):
        return t.select(*[F.round(c, 6).alias(c) if t.schema[c].dataType.typeName() == "double" else F.col(c) for c in sorted(variables.columns)])
    a, b = net(v.where(F.col("date_cible").isin(DATES_REJEU))), net(rejeu)
    return a.exceptAll(b).unionByName(b.exceptAll(a))


# COMMAND ----------
def controles(conso, meteo, variables) -> dict:
    """nom -> (table des anomalies, seuil accepté)"""
    attendues = spark.sql(f"""SELECT explode(sequence(TIMESTAMP'{regles.DEBUT_HISTORIQUE}', TIMESTAMP'{limite}' - INTERVAL 1 HOUR, INTERVAL 1 HOUR)) AS heure_utc""")
    trous = attendues.join(conso.where("consommation_mw IS NOT NULL"), "heure_utc", "left_anti")
    # Les deux heures de 2 h du passage à l'heure d'hiver sont vides exprès.
    paris = [F.from_utc_timestamp(F.col("heure_utc") + F.expr(f"INTERVAL {n} HOURS"), "Europe/Paris") for n in (-1, 0, 1)]
    trous = trous.where((paris[0] != paris[1]) & (paris[1] != paris[2]))
    vide = " OR ".join(f"{c} IS NULL" for c in METEO)
    return {
        "consommation : heure en double": (conso.groupBy("heure_utc").count().where("count > 1"), 0),
        "consommation : heures manquantes depuis le début": (trous, 3),
        "consommation : heures manquantes, 15 derniers jours": (trous.where(f"heure_utc >= TIMESTAMP'{limite}' - INTERVAL 15 DAYS"), 0),
        "consommation : valeur impossible": (conso.where(f"consommation_mw NOT BETWEEN {regles.CONSO_MIN} AND {regles.CONSO_MAX}"), 0),
        "météo : heure en double": (meteo.groupBy("ville", "heure_utc").count().where("count > 1"), 0),
        "météo : température impossible": (meteo.where("temperature_2m_previous_day2 NOT BETWEEN -35 AND 50"), 0),
        "variables : météo absente": (variables.where(vide), 0),
        "variables : calendrier absent": (variables.where("ferie IS NULL OR vacances_a IS NULL"), 0),
        "variables : heure en double": (variables.groupBy("heure_utc").count().where("count > 1"), 0),
        "fuite : consommation connue après 11 h la veille": (variables.where("derniere_conso_utc IS NULL OR derniere_conso_utc > limite_utc"), 0),
        "fuite : le rejeu sans le futur donne un autre résultat": (differences(variables), 0),
    }


def compter(ensemble: dict) -> dict:
    """Compte toutes les anomalies en une seule requête."""
    tout = None
    for nom, (table, _) in ensemble.items():
        ligne = table.agg(F.count("*").alias("n")).withColumn("controle", F.lit(nom))
        tout = ligne if tout is None else tout.unionByName(ligne)
    return {l.controle: l.n for l in tout.collect()}


vrais = controles(conso, meteo, variables)
resultats = [(nom, n, vrais[nom][1], n <= vrais[nom][1]) for nom, n in compter(vrais).items()]
ecart_lignes = abs(variables.count() - nb_attendu)
resultats.append(("variables : nombre d'heures différent de l'attendu", ecart_lignes, 0, ecart_lignes == 0))
(spark.createDataFrame(resultats, "controle string, anomalies long, seuil long, reussi boolean")
 .withColumn("controle_le", F.current_timestamp()).write.mode("append").saveAsTable(f"{G}.controle_qualite"))
rates = [f"{nom} : {n} (seuil {seuil})" for nom, n, seuil, ok in resultats if not ok]
if rates:
    raise ValueError("Contrôles ratés, traitement arrêté. " + " | ".join(rates))

# COMMAND ----------
# Preuve que les contrôles marchent : on abîme une copie en mémoire, le contrôle doit réagir.
hier = f"heure_utc >= TIMESTAMP'{limite}' - INTERVAL 5 HOURS"
une_heure = f"heure_utc = TIMESTAMP'{limite}' - INTERVAL 5 HOURS"
sabotages = {
    "consommation : heure en double": controles(conso.unionByName(conso.where(une_heure)), meteo, variables),
    "consommation : heures manquantes, 15 derniers jours": controles(conso.where(f"NOT ({hier})"), meteo, variables),
    "consommation : valeur impossible": controles(conso.withColumn("consommation_mw", F.expr(f"IF({une_heure}, 5, consommation_mw)")), meteo, variables),
    "variables : météo absente": controles(conso, meteo, variables.withColumn("temperature", F.lit(None).cast("double"))),
    "fuite : consommation connue après 11 h la veille": controles(conso, meteo, variables.withColumn("derniere_conso_utc", F.expr("limite_utc + INTERVAL 1 HOUR"))),
    "fuite : le rejeu sans le futur donne un autre résultat": controles(conso, meteo, variables.withColumn("conso_j2", F.col("conso_j2") + 1)),
}
detectes = compter({nom: s[nom] for nom, s in sabotages.items()})
aveugles = [nom for nom, n in detectes.items() if n <= sabotages[nom][nom][1]]
if aveugles:
    raise ValueError(f"Ces contrôles ne voient pas une erreur mise exprès : {aveugles}")
dbutils.notebook.exit(json.dumps({"controles": {r[0]: r[1] for r in resultats}, "sabotages_detectes": detectes}, ensure_ascii=False))
