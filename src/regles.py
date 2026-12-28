"""Règles du cahier des charges qui ne dépendent pas de Spark (testées sur le PC)."""
import datetime as dt
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
HEURE_PREVISION = 12   # R1 : prévision faite la veille à 12 h
HEURE_LIMITE_CONSO = 11  # R2 : consommation connue jusqu'à 11 h la veille
DEBUT_HISTORIQUE = dt.date(2023, 12, 1)
DEBUT_APPRENTISSAGE = dt.date(2024, 1, 22)
NB_VILLES = 12
# Bornes larges : au-delà, la valeur est une erreur, pas un record.
CONSO_MIN, CONSO_MAX = 20_000, 110_000


def date_a_prevoir(maintenant: dt.datetime) -> dt.date:
    """Demain à partir de 12 h (heure de Paris) ; avant 12 h, encore aujourd'hui."""
    local = maintenant.astimezone(PARIS)
    return local.date() + dt.timedelta(days=1 if local.hour >= HEURE_PREVISION else 0)


def limite_conso(date_cible: dt.date) -> dt.datetime:
    """Dernier instant de consommation connu pour prévoir cette date, en UTC."""
    veille = date_cible - dt.timedelta(days=1)
    return dt.datetime.combine(veille, dt.time(HEURE_LIMITE_CONSO), PARIS).astimezone(dt.timezone.utc)


def nb_heures(debut: dt.date, fin: dt.date) -> int:
    """Nombre d'heures réelles du début de `debut` à la fin de `fin`, en heure de Paris."""
    bornes = [dt.datetime.combine(j, dt.time(), PARIS).astimezone(dt.timezone.utc)
              for j in (debut, fin + dt.timedelta(days=1))]
    return int((bornes[1] - bornes[0]).total_seconds() // 3600)
