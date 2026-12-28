"""Télécharge sur le PC les données du projet, dans data/raw/ (jamais sur GitHub).

Usage : python src/telecharger_donnees.py [--depuis 2023-12-01]
Relancer remplace les fichiers. Un fichier n'est remplacé qu'une fois complet.
"""
import argparse
import csv
import datetime as dt
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from regles import date_a_prevoir, limite_conso

RACINE = Path(__file__).resolve().parent.parent
BRUT = RACINE / "data" / "raw"
ODRE = "https://odre.opendatasoft.com/api/explore/v2.1/catalog/datasets/{}/exports/csv"
METEO = "https://previous-runs-api.open-meteo.com/v1/forecast"
FERIES = "https://etalab.github.io/jours-feries-france-data/csv/jours_feries_metropole.csv"
VACANCES = "https://data.education.gouv.fr/api/explore/v2.1/catalog/datasets/fr-en-calendrier-scolaire/exports/csv"

# Une grande ville par région de France continentale (latitude, longitude).
VILLES = {
    "Paris": (48.85, 2.35), "Lyon": (45.76, 4.84), "Marseille": (43.30, 5.37),
    "Toulouse": (43.60, 1.44), "Bordeaux": (44.84, -0.58), "Lille": (50.63, 3.06),
    "Strasbourg": (48.58, 7.75), "Nantes": (47.22, -1.55), "Rennes": (48.11, -1.68),
    "Rouen": (49.44, 1.10), "Dijon": (47.32, 5.04), "Orleans": (47.90, 1.91),
}
# previous_day1 = prévu 24 h avant l'heure visée ; previous_day2 = 48 h avant.
VARIABLES = ["temperature_2m", "temperature_2m_previous_day1", "temperature_2m_previous_day2",
             "shortwave_radiation_previous_day2", "cloud_cover_previous_day2", "wind_speed_10m_previous_day2"]
DEBUT_METEO = dt.date(2024, 1, 1)


def lire(url: str, params: dict | None = None, essais: int = 4) -> bytes:
    """Télécharge une adresse ; attend et réessaie si le service est occupé."""
    for essai in range(1, essais + 1):
        try:
            r = requests.get(url, params=params, timeout=120)
            if r.status_code != 429 and r.status_code < 500:
                r.raise_for_status()
                return r.content
            probleme = f"code {r.status_code}"
        except (requests.ConnectionError, requests.Timeout) as e:
            probleme = type(e).__name__
        if essai < essais:
            print(f"  {probleme}, nouvel essai dans {20 * essai} s : {url}", flush=True)
            time.sleep(20 * essai)
    raise RuntimeError(f"Téléchargement impossible ({probleme}) : {url}")


def enregistrer(nom: str, contenu: bytes) -> str:
    provisoire = BRUT / (nom + ".tmp")
    provisoire.parent.mkdir(parents=True, exist_ok=True)
    provisoire.write_bytes(contenu)
    provisoire.replace(BRUT / nom)
    return f"{nom} : {len(contenu) / 1e6:.1f} Mo"


def chrono(fonction, *arguments) -> str:
    debut = time.perf_counter()
    return f"{fonction(*arguments)} en {time.perf_counter() - debut:.0f} s"


def eco2mix(jeu: str, depuis: str) -> str:
    colonnes = "date,heure,date_heure,nature,consommation,prevision_j1,prevision_j"
    params = {"select": colonnes, "where": f"date_heure >= date'{depuis}'", "order_by": "date_heure", "delimiter": ";"}
    contenu = lire(ODRE.format(jeu), params)
    if jeu.endswith("-tr"):
        # RTE remplace le temps réel par le consolidé au bout de quelques mois :
        # une copie par jour permet de garder les deux mesures.
        enregistrer(f"archive_temps_reel/{dt.date.today()}.csv", contenu)
    return enregistrer(f"{jeu}.csv", contenu)


def meteo(annee: int) -> str:
    """Toutes les villes pour une année. Une année terminée n'est téléchargée qu'une fois."""
    nom = f"meteo/meteo_{annee}.jsonl"
    aujourdhui = dt.date.today()
    fin = min(aujourdhui + dt.timedelta(days=1), dt.date(annee, 12, 31))
    # Une semaine de marge : le fichier doit avoir été écrit bien après la fin de l'année.
    if (BRUT / nom).exists() and dt.date.fromtimestamp((BRUT / nom).stat().st_mtime) > dt.date(annee + 1, 1, 7):
        return f"{nom} : déjà complet"
    reponse = json.loads(lire(METEO, {
        "latitude": ",".join(str(v[0]) for v in VILLES.values()),
        "longitude": ",".join(str(v[1]) for v in VILLES.values()),
        "hourly": ",".join(VARIABLES), "timezone": "UTC",
        "start_date": max(DEBUT_METEO, dt.date(annee, 1, 1)).isoformat(), "end_date": fin.isoformat(),
    }))
    lignes = [json.dumps({"ville": v, "hourly": r["hourly"]}) for v, r in zip(VILLES, reponse, strict=True)]
    return enregistrer(nom, "\n".join(lignes).encode())


def derniere_heure_complete(contenu: str) -> dt.datetime:
    """Fin de la dernière heure dont les deux demi-heures ont une consommation."""
    lues = {l["date_heure"] for l in csv.DictReader(contenu.splitlines(), delimiter=";") if l["consommation"]}
    instants = {dt.datetime.fromisoformat(i) for i in lues}
    demie = dt.timedelta(minutes=30)
    return max(i for i in instants if i.minute == 0 and i + demie in instants) + 2 * demie


def verifier_fraicheur() -> None:
    """Échoue si la consommation de la veille n'est pas encore publiée jusqu'à 11 h (R2)."""
    fin = derniere_heure_complete((BRUT / "eco2mix-national-tr.csv").read_text(encoding="utf-8-sig"))
    limite = limite_conso(date_a_prevoir(dt.datetime.now(dt.timezone.utc)))
    print(f"Consommation connue jusqu'à {fin:%d/%m %H:%M} UTC, il faut au moins {limite:%d/%m %H:%M} UTC")
    if fin < limite:
        raise RuntimeError("Données de RTE pas encore complètes")


def tout_telecharger(depuis: str = "2023-12-01") -> None:
    annees = range(DEBUT_METEO.year, (dt.date.today() + dt.timedelta(days=1)).year + 1)
    with ThreadPoolExecutor(5) as groupe:
        travaux = [
            groupe.submit(chrono, eco2mix, "eco2mix-national-cons-def", depuis),
            groupe.submit(chrono, eco2mix, "eco2mix-national-tr", depuis),
            *[groupe.submit(chrono, meteo, a) for a in annees],
            groupe.submit(chrono, lambda: enregistrer("jours_feries.csv", lire(FERIES))),
            groupe.submit(chrono, lambda: enregistrer("vacances_scolaires.csv", lire(VACANCES, {"delimiter": ";"}))),
        ]
        for t in travaux:
            print(t.result(), flush=True)


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--depuis", default="2023-12-01", type=lambda t: dt.date.fromisoformat(t).isoformat())
    tout_telecharger(a.parse_args().depuis)


if __name__ == "__main__":
    main()
