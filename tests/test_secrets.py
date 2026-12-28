"""Vérifie que les secrets et les données ne peuvent pas partir sur GitHub."""
import subprocess
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent


def est_ignore(chemin: str) -> bool:
    r = subprocess.run(["git", "check-ignore", "-q", "--no-index", chemin], cwd=RACINE)
    assert r.returncode in (0, 1), "git check-ignore n'a pas fonctionné"
    return r.returncode == 0


@pytest.mark.parametrize("chemin", [".env", ".env.local", ".databrickscfg", "data/raw/eco2mix.csv", "meteo.parquet"])
def test_fichier_bloque(chemin):
    assert est_ignore(chemin)


@pytest.mark.parametrize("chemin", [".env.example", "README.md", "src/connexion.py"])
def test_fichier_autorise(chemin):
    assert not est_ignore(chemin)


def test_modele_env_sans_valeur():
    lignes = (RACINE / ".env.example").read_text(encoding="utf-8").splitlines()
    variables = [l for l in lignes if l.strip() and not l.startswith("#")]
    assert variables
    assert all(l.endswith("=") for l in variables)
