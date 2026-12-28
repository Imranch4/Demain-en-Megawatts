# Étape 8 : le modèle

**Résultat sur la période de réglage (novembre 2024 à octobre 2025) : 1 271 MW d'erreur moyenne, contre 3 384 MW pour la règle simple, soit 62 % de moins.** Ce n'est pas le résultat final : le modèle a été choisi sur cette période, donc ce chiffre est un peu optimiste. Le test final est à l'étape 9.

## La méthode

1. Le modèle réapprend chaque mois, avec le passé seulement, jusqu'à trois mois avant (R13).
2. Toutes les méthodes sont notées sur les mêmes 8 756 heures.
3. La liste des essais est écrite dans [modele.py](../src/modele.py) avant de lancer. Chaque essai est noté dans **MLflow**, un journal qui garde les réglages et l'erreur.
4. Le programme refuse les dates du test final pendant le réglage.

## Les essais

| Méthode | Erreur moyenne | En % |
|---|---|---|
| Règle simple (même heure, une semaine avant) | 3 384 MW | 6,34 % |
| 1. LightGBM direct | 1 916 MW | 3,44 % |
| 2. Prévoir l'écart avec la semaine d'avant | 2 290 MW | 4,18 % |
| 3. Avec des colonnes calculées (froid, férié la semaine d'avant...) | 1 514 MW | 2,88 % |
| 4. Avec soleil, nuages et vent | 1 513 MW | 2,89 % |
| 5. Sans le jour de l'année | 1 491 MW | 2,85 % |
| 6. Autre façon de mesurer l'erreur en apprenant | 1 608 MW | 3,00 % |
| 7. Arbres plus petits | 1 521 MW | 2,90 % |
| 8. Tirage de colonnes au hasard | 1 594 MW | 2,98 % |
| 9. Droites seules, sans arbres | 1 375 MW | 2,67 % |
| **10. Droites, puis LightGBM** | **1 271 MW** | **2,45 %** |
| 11. Droites, puis petits arbres | 1 302 MW | 2,52 % |
| 12. Droites, puis peu d'arbres | 1 294 MW | 2,50 % |
| *RTE brut* | *1 308 MW* | *2,63 %* |
| *RTE corrigé de son écart habituel* | *905 MW* | *1,79 %* |

Le modèle est proche de RTE brut, mais **RTE corrigé reste nettement meilleur**. C'est lui la comparaison à retenir (R20).

## L'idée qui a le plus aidé

Après les huit premiers essais, l'analyse des erreurs a montré un problème : sous 2 °C, le modèle prévoyait en moyenne 2 252 MW de trop peu.

LightGBM est fait d'arbres de décision. Un arbre ne sait pas aller au-delà de ce qu'il a déjà vu, et l'apprentissage ne contenait qu'une partie d'un hiver. Une droite, elle, sait prolonger : « un degré de moins, tant de MW en plus ».

Le modèle retenu fait donc deux passages :

1. il part de la même heure, une semaine avant, et la corrige avec une régression linéaire (une droite) par heure : changement de froid, de chaleur, jour férié, vacances, matinée de la veille ;
2. LightGBM corrige ce qui reste.

## La fourchette à 80 %

La largeur dépend de la saison, d'après les erreurs passées : **± 2 766 MW de novembre à mars, ± 1 457 MW le reste de l'année**.

Chaque mois a été noté avec une largeur calculée sur les autres mois : 79,7 % des heures sont dans la fourchette. Mais ce n'est pas régulier : 59 % en avril, 68 % en janvier et 90 % en octobre. Trois autres méthodes ont été comparées sur le PC, sans passer par MLflow ; elles étaient plus larges.

Risque connu : au test final, le modèle aura appris sur plus d'hivers. La fourchette pourrait alors être trop large.

## Modèle figé

Les réglages sont dans [modele_fige.json](../src/modele_fige.json) depuis le 28 décembre 2026. Un test automatique échoue s'ils changent.

## La prévision quotidienne

[05_prevision](../databricks/05_prevision.py) est la septième tâche de la chaîne Airflow. Elle ajoute la prévision du lendemain dans la table `prevision`, sans jamais modifier les anciennes. Un jour manqué est calculé après coup et marqué `en_retard`, tout comme une prévision calculée après 13 h la veille.

La première prévision réelle est celle du 29 décembre 2026. Elle a été calculée le 28 à 22 h 53, donc marquée en retard.

## Limites

- Les 24 et 25 décembre, le 1er mai et le retour des vacances de janvier font partie des plus grosses erreurs de l'essai 5, celui qui a été analysé. Le modèle a vu trop peu de jours de ce type.
- En réel, la dernière consommation connue vient du temps réel, alors que le modèle a appris sur les données consolidées. L'effet sera mesuré par le suivi quotidien.

## Relancer le réglage

```powershell
.venv\Scripts\python src\executer.py --sans-depot --depuis reglage_modele   # environ 3 minutes
```

Détail des résultats : [08_reglage.json](resultats/08_reglage.json). Les essais sont visibles dans Databricks, menu **Experiments**.
