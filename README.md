# Demain en Mégawatts

[![Tests](https://github.com/Imranch4/Demain-en-Megawatts/actions/workflows/tests.yml/badge.svg)](https://github.com/Imranch4/Demain-en-Megawatts/actions/workflows/tests.yml)

**Combien d'électricité la France va-t-elle consommer demain, et peut-on se fier à la prévision ?**

Le projet prévoit la consommation du lendemain, puis compare cette prévision à une règle simple (même heure, une semaine avant) et à la prévision publiée la veille par RTE, le gestionnaire du réseau électrique.

## Avancement

- [x] 0. Préparation ([détails](docs/00_preparation.md))
- [x] 1. Besoin ([détails](docs/01_besoin.md))
- [ ] 2. Faisabilité
- [ ] 3. Cahier des charges
- [ ] 4. Architecture
- [ ] 5. Organisation
- [ ] 6. Données
- [ ] 7. Automatisation
- [ ] 8. Modèle
- [ ] 9. Évaluation
- [ ] 10. Tableau de bord Power BI
- [ ] 11. Documentation

## Installation (Windows)

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python outils\verifier_poste.py
.venv\Scripts\python -m pytest -q
```

Projet personnel, sans lien officiel avec RTE, Open-Meteo ou data.gouv.fr.
