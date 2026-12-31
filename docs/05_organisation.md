# Étape 5 : organisation

## Le suivi

Chaque tâche est une **issue** GitHub : une fiche avec un titre, une description et un état. Elles sont rangées dans un tableau **GitHub Projects** nommé « Demain en Mégawatts » (privé pour l'instant), avec trois colonnes : **Todo** (à faire), **In Progress** (en cours) et **Done** (terminé).

**35 tâches** au départ, dont 6 terminées. La liste complète est dans [outils/taches.py](../outils/taches.py).

| Étape | Issues | Contenu |
|---|---|---|
| 0 à 5 | #5 à #10 | De la préparation à l'organisation : **faites** |
| 6. Données | #11 à #16 | Bronze, Silver, Gold, contrôles de qualité |
| 7. Automatisation | #17 à #21 | Jeton, Airflow, chaîne quotidienne, rattrapage |
| 8. Modèle | #22 à #26 | Règle simple, LightGBM, fourchette, prévision quotidienne |
| 9. Évaluation | #27 à #30 | Test final, comparaison avec RTE, plus grosses erreurs |
| 10. Power BI | #31 à #35 | Trois pages et 15 chiffres vérifiés |
| 11. Documentation | #36 à #38 | README, vidéo, passage en public |
| Plus tard | #39 | Version 2 : les 12 régions |

Les numéros commencent à 5 : GitHub numérote ensemble les issues et les pull requests.

## Les tâches en dehors du code

| Tâche | Pourquoi |
|---|---|
| #17 Créer le jeton Databricks | La clé est secrète : elle ne va jamais sur GitHub |
| #38 Rendre le dépôt public | Tout l'historique devient visible |

## Les habitudes de travail

- **Une branche et une pull request par étape**, fusionnée quand les tests automatiques passent.
- **Fermer une tâche** : `Closes #12` dans la description de la pull request ferme la tâche n° 12 à la fusion.
- **Une tâche est terminée** quand son résultat est vérifié. Une cible manquée est écrite, puis la tâche est fermée.

## L'ordre à respecter

- Le test final (#27) attend que le modèle soit figé (#25).
- Deux tâches dépendent du temps : tenir 7 jours sans trou (#21), et comparer le temps réel au consolidé (#30), possible quand RTE aura publié novembre 2026. Elles n'empêchent pas d'avancer.
