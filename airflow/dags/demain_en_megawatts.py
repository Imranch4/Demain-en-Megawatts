"""Chaîne quotidienne : télécharger, déposer, transformer, contrôler, prévoir, exporter.

Chaque lancement reprend tout l'historique : il rattrape donc à lui seul tous les
jours où le PC était éteint (règle R6). Au réveil, Airflow lance au plus deux
exécutions : le premier horaire manqué, puis le plus récent.
"""
import os
import sys
from datetime import timedelta

import pendulum
from airflow.sdk import dag, task

sys.path.insert(0, "/opt/projet/src")


@dag(
    dag_id="demain_en_megawatts",
    # 12 h 15 à Paris : la prévision est faite « à 12 h », données de 11 h comprises.
    schedule=os.environ.get("MEGAWATTS_PLANNING", "15 12 * * *"),
    start_date=pendulum.datetime(2026, 12, 28, tz="Europe/Paris"),
    catchup=False,  # après une absence : pas une exécution par jour manqué
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5), "execution_timeout": timedelta(minutes=12)},
    tags=["megawatts"],
)
def chaine():
    @task(retries=4, retry_delay=timedelta(minutes=10))
    def telecharger():
        import telecharger_donnees as t
        t.tout_telecharger()
        t.verifier_fraicheur()  # trop tôt : Airflow réessaie dans 10 minutes

    @task
    def deposer():
        from connexion import client
        from executer import deposer as envoyer
        envoyer(client())

    @task
    def notebook(nom: str):
        from connexion import client
        from executer import lancer
        if not lancer(client(), [nom]):
            raise RuntimeError(f"Le notebook {nom} a échoué, voir le détail au-dessus")

    @task
    def exporter():
        from exporter_power_bi import main as copier
        copier()  # fichiers lus par Power BI

    etapes = [telecharger(), deposer()]
    for nom in ("01_bronze", "02_silver", "03_gold", "04_qualite", "05_prevision"):
        etapes.append(notebook.override(task_id=nom[3:])(nom))
    etapes.append(exporter())
    for avant, apres in zip(etapes, etapes[1:]):
        avant >> apres


chaine()
