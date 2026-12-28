# Étape 10 : tableau de bord Power BI

Trois pages, une question par page.

## 1. Prévision de demain

![Prévision de demain](images/prevision_demain.png)

La courbe du lendemain, la fourchette, le pic, le creux et l'heure du calcul. Si la prévision a été calculée après l'heure prévue, la page l'écrit : « en retard ». C'est le cas de cette première prévision, faite le soir de la mise en route.

## 2. Qualité des prévisions

![Qualité des prévisions](images/qualite_previsions.png)

Le modèle, la règle simple et RTE, notés sur les mêmes heures. Une liste permet de choisir la période : test final, réglage ou suivi réel. **RTE corrigé reste meilleur que notre modèle, et la page le dit.** Le suivi réel est vide au départ : il se remplit quand la vraie consommation des jours prévus est connue.

## 3. Analyse des erreurs

![Analyse des erreurs](images/analyse_erreurs.png)

L'erreur selon la température, le type de jour et l'heure, puis les dix pires journées.

## D'où viennent les données

```mermaid
flowchart LR
  A[Tables Gold dans Databricks] --> B[Tâche exporter d'Airflow] --> C[7 fichiers Parquet sur le PC] --> D[Power BI : 7 tables, 6 relations, 23 mesures]
```

- Power BI lit des fichiers copiés, pas Databricks en direct. Aucun jeton n'est donc enregistré dans le rapport.
- La copie est la huitième tâche d'Airflow. Les fichiers sont à jour après chaque passage réussi, mais **Power BI Desktop ne se recharge pas seul** : il faut cliquer sur « Actualiser ».
- Le rapport est écrit par un programme (`outils/creer_powerbi.py`), au format projet. Git montre donc chaque changement. Relancer ce programme efface les modifications faites à la main dans Power BI.

## Ouvrir le rapport

1. Copier les données : `.venv\Scripts\python src\exporter_power_bi.py` (inutile si Airflow vient de passer).
2. Double-cliquer sur `powerbi/Demain en Megawatts.pbip`.
3. Onglet **Accueil**, bouton **Actualiser**.
4. Choisir une page en bas de la fenêtre, puis la période en haut à droite (pages 2 et 3).

Les fichiers sont dans `C:/Users/Public/demain-en-megawatts`. Ce dossier n'est pas sur GitHub.

## Vérification

15 chiffres lus dans Power BI ont été recalculés en SQL dans Databricks : **15 identiques sur 15** ([détail](resultats/10_powerbi.json)). Pour les pages 2 et 3, le SQL reprend la vraie consommation dans Silver, pas dans Gold : une erreur entre les deux se verrait.

La chaîne complète à huit tâches a réussi le 28 décembre 2026 en moins de 5 minutes, puis les 15 chiffres ont été vérifiés de nouveau avec les fichiers écrits par Airflow.

Pour refaire la vérification, rapport ouvert : `.venv\Scripts\python outils\verifier_powerbi.py`. Il faut le serveur Power BI Modeling MCP de Microsoft sur le PC.

## Limites

- Le rapport s'ouvre sur ce PC. Il n'est pas publié en ligne.
- « RTE corrigé » n'est pas encore calculé pour le suivi réel.
- Les pourcentages s'affichent avec un point ou une virgule selon la langue de Power BI.
