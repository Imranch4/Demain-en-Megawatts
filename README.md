# Demain en Mégawatts

[![Tests](https://github.com/Imranch4/Demain-en-Megawatts/actions/workflows/tests.yml/badge.svg)](https://github.com/Imranch4/Demain-en-Megawatts/actions/workflows/tests.yml)

**Combien d'électricité la France va-t-elle consommer demain, et peut-on se fier à la prévision ?**

Le projet prévoit la consommation du lendemain, puis compare cette prévision à une règle simple (même heure, une semaine avant) et à la prévision publiée la veille par RTE, le gestionnaire du réseau électrique.

**Résultat du test final** (novembre 2025 à octobre 2026) : 1 098 MW d'erreur moyenne, soit 2,13 %. C'est 68,5 % de moins que la règle simple. Corrigée de son écart habituel, la prévision de RTE reste meilleure (901 MW).

## Avancement

- [x] 0. Préparation ([détails](docs/00_preparation.md))
- [x] 1. Besoin ([détails](docs/01_besoin.md))
- [x] 2. Faisabilité ([détails](docs/02_faisabilite.md))
- [x] 3. Cahier des charges ([détails](docs/03_cahier_des_charges.md))
- [x] 4. Architecture ([détails](docs/04_architecture.md))
- [x] 5. Organisation ([détails](docs/05_organisation.md))
- [x] 6. Données ([détails](docs/06_donnees.md))
- [x] 7. Automatisation ([détails](docs/07_automatisation.md))
- [x] 8. Modèle ([détails](docs/08_modele.md))
- [x] 9. Évaluation ([détails](docs/09_evaluation.md))
- [x] 10. Tableau de bord Power BI ([détails](docs/10_power_bi.md))
- [ ] 11. Documentation

## Installation (Windows)

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python src\telecharger_donnees.py
.venv\Scripts\python src\executer.py
.venv\Scripts\python outils\verifier_poste.py
.venv\Scripts\python -m pytest -q
```

## Sources

- Consommation et prévision : RTE, éCO2mix, via ODRÉ (Licence Ouverte 2.0)
- Météo : [Weather data by Open-Meteo.com](https://open-meteo.com/) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/))
- Jours fériés et vacances scolaires : data.gouv.fr (Licence Ouverte 2.0)

Projet personnel, sans lien officiel avec RTE, Open-Meteo ou data.gouv.fr.
