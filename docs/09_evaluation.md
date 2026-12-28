# Étape 9 : test final

Période : **novembre 2025 à octobre 2026**, soit 8 754 heures jamais utilisées pour choisir ou régler le modèle. Comme en vrai, il réapprend chaque mois avec le passé seulement, jusqu'à trois mois avant (R13).

| Méthode | Erreur moyenne | En % | Écart moyen signé |
|---|---|---|---|
| Règle simple (même heure, une semaine avant) | 3 489 MW | 6,50 % | -6 MW |
| RTE brut | 1 398 MW | 2,75 % | -1 137 MW |
| **Notre modèle** | **1 098 MW** | **2,13 %** | **-34 MW** |
| **RTE corrigé de son écart habituel** | **901 MW** | **1,78 %** | **-93 MW** |

## Ce qu'on peut dire

- **Le modèle est utile.** Il se trompe 68,5 % de moins que la règle simple. La cible était 20 %. En retirant des semaines au hasard 1 000 fois, il gagne à chaque fois (intervalle à 95 % : de 63 à 73 % de moins).
- **RTE reste meilleur.** Dans la comparaison juste, l'erreur du modèle est 22 % plus élevée que celle de RTE corrigé (intervalle à 95 % : de 10 à 36 %).
- **Il ne faut pas dire « le modèle bat RTE ».** Il fait mieux que RTE brut, mais RTE brut et la consommation finale ne semblent pas se compter de la même façon ([étape 2](02_faisabilite.md)).
- **La fourchette à 80 % est honnête.** Elle contient la vraie valeur dans 83,6 % des cas ; la cible était de 75 à 85 %.

## Où le modèle se trompe

| Situation | Heures | Modèle | RTE corrigé | Dans la fourchette |
|---|---|---|---|---|
| Moins de 2 °C | 322 | 2 331 MW | 1 103 MW | 66 % |
| 2 à 8 °C | 1 634 | 1 348 MW | 930 MW | 87 % |
| 8 à 15 °C | 2 935 | 1 150 MW | 882 MW | 84 % |
| 15 à 20 °C | 1 516 | 826 MW | 862 MW | 86 % |
| Plus de 20 °C | 2 347 | 867 MW | 900 MW | 82 % |
| Jours fériés | 263 | 1 683 MW | 1 431 MW | 65 % |

Au-dessus de 15 °C, le modèle fait à peu près aussi bien que RTE corrigé. **La différence vient surtout du froid.** Par grand froid et les jours fériés, la fourchette est trop étroite : l'analyste doit prendre une marge plus grande.

## Les dix pires jours

L'erreur est la moyenne de la journée. « Trop bas » veut dire que le modèle a prévu moins que la réalité.

| Date | Erreur | Sens | Ce qu'on observe |
|---|---|---|---|
| 05/01/2026 | 5 176 MW | Trop bas | Rentrée après Noël et grand froid (-1,8 °C) |
| 22/02/2026 | 4 434 MW | Trop haut | Redoux : 10,4 °C, contre 4,7 °C une semaine avant |
| 26/02/2026 | 4 389 MW | Trop haut | Redoux : 11,8 °C, contre 8,2 °C |
| 08/11/2025 | 4 358 MW | Trop haut | La semaine d'avant était un jour férié (1er novembre) |
| 01/11/2025 | 4 312 MW | Trop bas | Jour férié tombé un samedi |
| 07/01/2026 | 4 258 MW | Trop bas | Rentrée et grand froid |
| 06/01/2026 | 4 026 MW | Trop bas | Rentrée et grand froid |
| 17/01/2026 | 3 594 MW | Trop haut | Redoux : 7,5 °C, contre 3,8 °C |
| 25/12/2025 | 3 212 MW | Trop haut | Noël, et froid soudain : 0,8 °C, contre 9,9 °C |
| 31/10/2026 | 3 166 MW | Trop haut | Pas d'explication claire |

**Ce qui est mesuré :** l'erreur grandit quand la température change par rapport à la semaine d'avant. Elle est de 938 MW pour un écart de moins de 2 °C, et de 1 294 MW au-delà de 5 °C.

**Ce qui est supposé :** le modèle part de la consommation de la semaine d'avant. Quand cette semaine était inhabituelle (vacances, jour férié, froid), sa correction est trop forte ou trop faible. Il a aussi vu peu de rentrées, de jours fériés un samedi et de grands froids.

La météo prévue 48 h avant n'explique pas les erreurs de janvier : elle annonçait 0,6 à 1,4 °C de moins que la dernière prévision, ce qui aurait plutôt dû faire prévoir trop haut.

## Comment le test a été fait

1. Le modèle était figé depuis l'étape 8, avec un test automatique qui le vérifie.
2. Le programme du test a été envoyé sur GitHub **avant** d'être lancé (commits `ffa38bc`, puis `0f66371`).
3. Un premier lancement s'est arrêté sur une erreur technique, avant tout calcul : aucun résultat n'a été produit ni vu. L'écriture des tables a été corrigée, puis le test a été mené au bout une seule fois.
4. Le programme refuse maintenant de se relancer.
5. Un calcul SQL séparé, sur les données gardées, donne les mêmes erreurs pour les quatre méthodes et la même part dans la fourchette.

Le modèle ne sera pas modifié pour améliorer ces chiffres (R14).

## Les limites

- Le test rejoue le passé avec la consommation consolidée. En vrai, le modèle reçoit le temps réel : le suivi quotidien dira si l'erreur est la même.
- L'année 2026 est consolidée, pas encore définitive.
- La correction de RTE est notre calcul, pas un chiffre de RTE. Son heure de prévision n'est pas connue.
- La comparaison entre temps réel et consolidé (tâche #30) attend que RTE publie novembre 2026.

Détail : [09_test_final.json](resultats/09_test_final.json).
