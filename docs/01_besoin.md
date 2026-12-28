# Étape 1 : besoin

## Pour qui ?

**Inès** (personnage fictif) est analyste énergie chez un fournisseur d'électricité. Chaque jour, elle prépare les achats d'électricité du lendemain.

## Son problème

L'électricité se stocke mal : il faut en prévoir à peu près autant que les clients vont en consommer. Si la prévision est trop basse ou trop haute, l'écart doit être corrigé, et cela peut coûter cher.

Inès peut trouver des prévisions. Il lui manque une réponse claire à trois questions :

1. Combien la France va-t-elle consommer demain, heure par heure ?
2. À quel point peut-on se fier à cette prévision ?
3. Quand se trompe-t-elle le plus, et pourquoi (froid, jour férié, vacances) ?

## Objectif

Donner chaque jour la prévision du lendemain pour la France entière, **avec une fourchette et l'historique de ses erreurs**.

La décision reste celle d'Inès : l'outil l'aide à savoir quand prendre une marge de sécurité.

## Comment saura-t-on que c'est réussi ?

Ces cibles sont des choix, écrits **avant** d'avoir regardé les données. Elles ne seront pas changées après les résultats.

| Question | Cible |
|---|---|
| Le modèle est-il utile ? | Erreur moyenne au moins 20 % plus basse que la règle simple (même heure, une semaine avant) |
| La fourchette est-elle honnête ? | Une fourchette annoncée à 80 % contient la vraie valeur dans 75 à 85 % des cas |
| La prévision est-elle réaliste ? | 100 % des informations utilisées étaient connues au moment de prévoir, météo comprise |
| Le tableau de bord est-il juste ? | 15 chiffres sur 15 identiques entre Power BI et un calcul SQL séparé |
| L'automatisation tient-elle ? | 7 jours de suite traités sans trou, rattrapage compris si le PC était éteint |

**Face à RTE, il n'y a pas de cible de victoire.** RTE est le gestionnaire du réseau : c'est son métier, avec plus de données. Le projet mesure l'écart et le publie, même s'il est défavorable.

L'erreur moyenne est l'écart moyen, en mégawatts (MW), entre la prévision et la réalité, sans tenir compte du signe. Elle sera aussi donnée en pourcentage.

## Ce que le projet ne cherche pas à faire

- prévoir les prix ou la production d'électricité ;
- prévoir la consommation d'un fournisseur ou d'un client précis ;
- remplacer les prévisions officielles pour gérer le réseau.
