"""Dépose les fichiers et le code dans Databricks, puis lance les notebooks dans l'ordre.

Usage : python src/executer.py
        python src/executer.py --sans-depot            (relance seulement les calculs)
        python src/executer.py --sans-depot --depuis 03_gold
"""
import argparse
import io
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

from databricks.sdk.service.jobs import NotebookTask, SubmitTask, TaskDependency
from databricks.sdk.service.workspace import ImportFormat, Language

from connexion import RACINE, client, sql

BRUT = RACINE / "data" / "raw"
VOLUME = "/Volumes/workspace/megawatts_bronze/fichiers"
NOTEBOOKS = ["01_bronze", "02_silver", "03_gold", "04_qualite", "05_prevision"]
REGLAGE = "reglage_modele"  # lancé à la main : python src/executer.py --sans-depot --depuis reglage_modele
TEST = "test_final"  # python src/executer.py --test repetition, puis une seule fois --test final
MODULES = ["regles.py", "variables.py", "modele.py", "modele_fige.json"]


def fichiers() -> dict[Path, str]:
    """Fichier du PC -> place dans Databricks."""
    f = {BRUT / "eco2mix-national-cons-def.csv": "eco2mix/consolide.csv"}
    f |= {c: f"eco2mix/temps_reel_{c.name}" for c in sorted((BRUT / "archive_temps_reel").glob("*.csv"))}
    f |= {c: f"meteo/{c.name}" for c in sorted((BRUT / "meteo").glob("*.jsonl"))}
    return f | {BRUT / n: n for n in ("jours_feries.csv", "vacances_scolaires.csv")}


def deposer(w) -> None:
    for couche in ("bronze", "silver", "gold"):
        sql(w, f"CREATE SCHEMA IF NOT EXISTS workspace.megawatts_{couche}")
    sql(w, "CREATE VOLUME IF NOT EXISTS workspace.megawatts_bronze.fichiers")
    with ThreadPoolExecutor(4) as equipe:
        list(equipe.map(lambda f: w.files.upload(f"{VOLUME}/{f[1]}", io.BytesIO(f[0].read_bytes()), overwrite=True), fichiers().items()))
    print(f"{len(fichiers())} fichiers déposés")


def lancer(w, notebooks: list[str], mode: str | None = None) -> bool:
    dossier = f"/Workspace/Users/{w.current_user.me().user_name}/demain-en-megawatts"
    w.workspace.mkdirs(dossier)
    for m in MODULES:
        w.workspace.upload(f"{dossier}/{m}", (RACINE / "src" / m).read_bytes(), format=ImportFormat.RAW, overwrite=True)
    for n in notebooks:
        w.workspace.upload(f"{dossier}/{n}", (RACINE / "databricks" / f"{n}.py").read_bytes(),
                           format=ImportFormat.SOURCE, language=Language.PYTHON, overwrite=True)
    taches = [SubmitTask(task_key=n, notebook_task=NotebookTask(notebook_path=f"{dossier}/{n}", base_parameters={"mode": mode} if mode else None),
                         depends_on=[TaskDependency(notebooks[i - 1])] if i else None) for i, n in enumerate(notebooks)]
    attente = w.jobs.submit(run_name="demain-en-megawatts", tasks=taches)
    try:
        attente.result(timeout=timedelta(minutes=9))
    except Exception as erreur:  # le détail de chaque tâche est affiché juste après
        print("Échec :", str(erreur)[:200])
    reussi = True
    for t in sorted(w.jobs.get_run(attente.run_id).tasks, key=lambda t: notebooks.index(t.task_key)):
        etat = t.state.result_state.value if t.state.result_state else str(t.state.life_cycle_state)
        reussi &= etat == "SUCCESS"
        sortie = w.jobs.get_run_output(t.run_id)
        resultat = sortie.notebook_output.result if sortie.notebook_output else None
        duree = f"{((t.end_time or 0) - (t.start_time or 0)) / 1000:.0f} s"
        texte = json.dumps(json.loads(resultat), ensure_ascii=False, indent=1) if resultat else re.sub(r"\x1b\[[\d;]*m", "", sortie.error or "")[:700]
        print(f"{t.task_key} {etat} {duree}\n{texte}")
        sortie_json = {(REGLAGE, None): "08_reglage.json", (TEST, "final"): "09_test_final.json"}.get((t.task_key, mode))
        if sortie_json and resultat:
            (RACINE / "docs" / "resultats" / sortie_json).write_text(texte + "\n", encoding="utf-8")
    return reussi


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--sans-depot", action="store_true")
    a.add_argument("--depuis", choices=[*NOTEBOOKS, REGLAGE], default=NOTEBOOKS[0])
    a.add_argument("--test", choices=["repetition", "final"])
    a = a.parse_args()
    debut = time.time()
    w = client()
    if a.test:
        return 0 if lancer(w, [TEST], a.test) else 1
    if not a.sans_depot:
        deposer(w)
    reussi = lancer(w, [REGLAGE] if a.depuis == REGLAGE else NOTEBOOKS[NOTEBOOKS.index(a.depuis):])
    print(f"Durée totale : {time.time() - debut:.0f} s")
    return 0 if reussi else 1


if __name__ == "__main__":
    raise SystemExit(main())
