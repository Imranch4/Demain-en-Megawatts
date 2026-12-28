import datetime as dt

from telecharger_donnees import derniere_heure_complete


def test_une_heure_a_moitie_publiee_ne_compte_pas():
    contenu = "\n".join(["date_heure;consommation", "2026-12-28T09:00:00+00:00;50000", "2026-12-28T09:30:00+00:00;50000",
                         "2026-12-28T10:00:00+00:00;50000", "2026-12-28T10:30:00+00:00;"])
    assert derniere_heure_complete(contenu) == dt.datetime(2026, 12, 28, 10, tzinfo=dt.timezone.utc)
