# Demain en Mégawatts

[![Tests](https://github.com/Imranch4/Demain-en-Megawatts/actions/workflows/tests.yml/badge.svg)](https://github.com/Imranch4/Demain-en-Megawatts/actions/workflows/tests.yml) · [English version](README.en.md) · [**Vidéo (1 min 54)**](docs/video/demain-en-megawatts.mp4)

**Combien d'électricité la France va-t-elle consommer demain, et peut-on se fier à la prévision ?** Chaque jour, le projet prévoit les 24 heures du lendemain, donne une marge d'erreur, puis se compare à une règle simple et à la prévision de RTE, le gestionnaire du réseau électrique.

![Prévision de demain](docs/images/prevision_demain.png)

## Le résultat

Test sur une année mise de côté, de novembre 2025 à octobre 2026 (8 754 heures) :

| Méthode | Erreur moyenne | En % |
|---|---|---|
| Règle simple : même heure, une semaine avant | 3 489 MW | 6,50 % |
| RTE brut | 1 398 MW | 2,75 % |
| **Notre modèle** | **1 098 MW** | **2,13 %** |
| **RTE corrigé de son écart habituel** | **901 MW** | **1,78 %** |

- **Le modèle est utile :** il se trompe 68,5 % de moins que la règle simple. La cible, fixée avant de voir les données, était de 20 %.
- **RTE reste meilleur.** RTE brut et la consommation finale ne semblent pas se compter de la même façon. Une fois cet écart retiré, l'erreur du modèle est 22 % plus élevée que celle de RTE.
- **La marge annoncée est honnête :** la vraie valeur était dans la fourchette dans 83,6 % des cas, pour un objectif de 80 %.
- **Il faut se méfier du grand froid :** sous 2 °C, l'erreur double (2 331 MW).

Les règles étaient écrites avant le test, qui n'a donné qu'un seul résultat, gardé tel quel : [le détail](docs/09_evaluation.md).

## Le rapport Power BI

| Page | Question |
|---|---|
| Prévision de demain | Combien, à quelle heure, et avec quelle marge ? |
| Qualité des prévisions | Peut-on s'y fier ? |
| Analyse des erreurs | Quand faut-il se méfier ? |

![Qualité des prévisions](docs/images/qualite_previsions.png)

<details>
<summary>Voir la page Analyse des erreurs</summary>

![Analyse des erreurs](docs/images/analyse_erreurs.png)

</details>

Le rapport n'est pas publié en ligne : la vidéo et les captures le remplacent.

## Comment ça marche

```mermaid
flowchart LR
  W["RTE éCO2mix<br/>Open-Meteo<br/>data.gouv.fr"] --> A["Airflow<br/>chaque jour à 12 h 15"]
  subgraph Databricks
    B["Bronze<br/>copie exacte"] --> S["Silver<br/>nettoyé"] --> G["Gold<br/>prêt à analyser"] --> Q["12 contrôles"] --> M["Modèle<br/>droites + LightGBM"]
  end
  A --> B
  M --> P["Power BI<br/>3 pages"]
```

1. **Rien ne vient du futur.** Pour prévoir demain, le modèle utilise seulement ce qui était connu la veille à midi. La météo est celle prévue 48 heures avant, jamais la vraie.
2. **Le modèle part de la même heure, une semaine avant.** Une régression linéaire la corrige selon la température et le calendrier, puis LightGBM corrige ce qui reste.
3. **Si un contrôle échoue, tout s'arrête.** Mieux vaut aucune prévision qu'une prévision fausse.
4. **Une prévision enregistrée n'est jamais modifiée.** Si elle est calculée en retard, le rapport l'écrit.

**Outils :** Databricks Free Edition (PySpark, Delta, SQL), Airflow dans Docker, LightGBM, scikit-learn, MLflow, Power BI, GitHub Actions.

**Spark n'est pas nécessaire pour ce volume.** Il y a environ 26 000 heures de données : un PC avec pandas suffirait. PySpark est utilisé pour travailler comme sur une plateforme d'entreprise.

## Comment les chiffres sont vérifiés

- **Power BI et SQL :** 15 chiffres sur 15 identiques.
- **Nettoyage :** un second calcul, écrit avec pandas, donne les mêmes valeurs que Databricks.
- **Dans la chaîne :** 12 contrôles bloquent en cas d'erreur. Six erreurs ont été ajoutées exprès, et toutes ont été détectées.
- **Sur GitHub :** 31 tests se lancent à chaque modification. L'un d'eux échoue si le modèle figé change.

## Les limites

- **Peu d'hivers pour apprendre :** la météo prévue 48 heures avant n'existe que depuis janvier 2024. Le modèle connaît mal le grand froid, les jours fériés et la rentrée de janvier.
- **La fourchette est trop étroite dans ces cas-là :** elle contient la vraie valeur 66 fois sur 100 sous 2 °C, et 65 fois sur 100 les jours fériés.
- **Le suivi en conditions réelles commence à peine.** La première prévision est celle du 29 décembre 2026. Les 7 jours de suite sans trou, prévus au départ, restent à prouver.
- **Le test utilise les données corrigées par RTE.** Chaque jour, le modèle reçoit des données en temps réel, un peu différentes. L'effet n'est pas encore mesuré.
- **La chaîne tourne sur un PC.** S'il est éteint à 12 h 15, la prévision part plus tard.
- **Le modèle prévoit la France entière**, pas les régions. Il ne remplace pas une prévision officielle.

## Relancer le projet (Windows)

Il faut Python 3.13, Docker Desktop, Power BI Desktop et un compte Databricks Free Edition.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q                      # les tests, sans Databricks
copy .env.example .env                                 # puis le remplir ; il ne va jamais sur GitHub
.venv\Scripts\python src\telecharger_donnees.py        # les données publiques
.venv\Scripts\python src\executer.py                   # Bronze, Silver, Gold, contrôles, prévision
```

La page « Qualité » demande aussi le réglage et le test ([étape 8](docs/08_modele.md), [étape 9](docs/09_evaluation.md)). Pour lancer la chaîne chaque jour : `docker compose up -d --build` ([étape 7](docs/07_automatisation.md)). Pour ouvrir le rapport : [étape 10](docs/10_power_bi.md).

## La documentation

[Préparation](docs/00_preparation.md) · [Besoin](docs/01_besoin.md) · [Faisabilité](docs/02_faisabilite.md) · [Règles](docs/03_cahier_des_charges.md) · [Architecture](docs/04_architecture.md) · [Organisation](docs/05_organisation.md) · [Données](docs/06_donnees.md) · [Automatisation](docs/07_automatisation.md) · [Modèle](docs/08_modele.md) · [Évaluation](docs/09_evaluation.md) · [Power BI](docs/10_power_bi.md) · [Vidéo](docs/11_video.md)

## Données et mentions

- Consommation et prévision : RTE, éCO2mix, via ODRÉ (Licence Ouverte 2.0)
- Météo : [Weather data by Open-Meteo.com](https://open-meteo.com/) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), moyenne de 12 grandes villes
- Jours fériés et vacances scolaires : data.gouv.fr (Licence Ouverte 2.0)

Projet personnel, **sans lien officiel** avec RTE, Open-Meteo ou data.gouv.fr.
