# Étape 3 : cahier des charges de la version 1

Ces règles sont fixées avant de construire le modèle. Tout changement sera noté dans « Modifications », en bas de page.

## Ce que fait la version 1

- Prévoir la consommation de la **France continentale** (hors Corse), heure par heure, pour toute la journée du lendemain.
- Donner une fourchette à 80 % autour de chaque prévision.
- Comparer chaque jour la prévision à la réalité, à la règle simple et à RTE.
- Montrer le tout dans un rapport Power BI de 3 pages : prévision de demain, qualité des prévisions, analyse des erreurs.

## Ce qu'elle ne fait pas

- Les 12 régions (version 2, si tout fonctionne).
- Les prix, la production et les échanges d'électricité.
- Une prévision au-delà de demain, ou corrigée en cours de journée.
- Une mise à jour garantie : Airflow tourne sur un PC, qui peut être éteint.

## Les règles

### Ce qu'on a le droit de savoir

| N° | Règle |
|---|---|
| R1 | La prévision est faite **la veille à 12 h**, heure de Paris. |
| R2 | Consommation : seulement les heures terminées la veille à 11 h au plus tard. L'heure de marge couvre le délai de publication. |
| R3 | Météo : seulement la série prévue 48 h avant l'heure visée (`previous_day2`), donc toujours connue la veille à 12 h. |
| R4 | Jours fériés et vacances scolaires : autorisés, car ils sont publiés longtemps à l'avance. |
| R5 | La prévision de RTE n'est **jamais** donnée au modèle. Elle sert seulement à comparer. |
| R6 | Si le calcul est lancé en retard, il utilise quand même les seules informations permises à 12 h, et la prévision est marquée « calculée en retard ». |

### Les données

| N° | Règle |
|---|---|
| R7 | Pas de temps : l'heure. La valeur est la moyenne des deux demi-heures, en MW. S'il en manque une, l'heure reste vide. |
| R8 | Les instants sont stockés en temps universel (UTC), et affichés à l'heure de Paris. |
| R9 | Heure d'été : la fausse heure de 2 h est supprimée. Heure d'hiver : l'heure manquante reste vide. |
| R10 | Météo de la France : moyenne simple de 12 grandes villes, une par région. Une moyenne selon la population pourra être essayée à l'étape 8. |
| R11 | Température d'abord. Ensoleillement, nuages et vent sont essayés à l'étape 8, et gardés seulement s'ils réduisent l'erreur sur la période de réglage. |

### Les périodes

| Période | Dates | Usage |
|---|---|---|
| Apprentissage | à partir du 22/01/2024 | Le modèle apprend |
| Réglage | 01/11/2024 au 31/10/2025 | Choisir le modèle, les colonnes et la fourchette |
| **Test final** | **01/11/2025 au 31/10/2026** | Mesurer le résultat, **une seule fois** |
| Suivi réel | à partir de la mise en route | Juger les vraies prévisions quotidiennes |

| N° | Règle |
|---|---|
| R12 | Réglage et test couvrent chacun 12 mois, donc toutes les saisons. |
| R13 | Le modèle réapprend au début de chaque mois, avec le passé seulement. Pour prévoir un mois, il apprend jusqu'à trois mois avant : pour novembre, jusqu'à fin août. Ce délai imite celui des données consolidées. |
| R14 | Les réglages sont figés avant le test final. Après le test, on ne modifie plus le modèle pour améliorer le chiffre. |

### La comparaison

| N° | Règle |
|---|---|
| R15 | Règle simple : consommation à la même heure de l'horloge, 7 jours avant. |
| R16 | Mesure principale : erreur moyenne en MW. En complément : erreur en %, écart moyen signé (prévoit-on trop haut ou trop bas ?) et part des heures dans la fourchette. |
| R17 | Toutes les méthodes sont notées sur exactement les mêmes heures. |
| R18 | Le modèle est « utile » si son erreur est au moins 20 % plus basse que celle de la règle simple **et** si l'avantage résiste au hasard : on retire au sort des semaines entières 1 000 fois, et l'avantage doit rester dans au moins 95 % des tirages. |
| R19 | RTE est présenté de deux façons : **brut**, et **corrigé** de son écart habituel avec les données définitives. Cette correction est calculée par heure de la journée, sur les 12 derniers mois disponibles selon le délai de R13. |
| R20 | Le résultat mis en avant est la comparaison avec RTE **corrigé**, la plus difficile pour notre modèle. |

## Les limites acceptées

- **Données d'hier.** Le test rejoue le passé avec la consommation consolidée. En vrai, à 12 h, seul le temps réel existe, et il se compte un peu autrement. Le test peut donc être un peu optimiste. Le suivi réel montrera l'effet.
- **Heure de RTE.** L'heure à laquelle RTE fait sa prévision n'est pas connue. RTE peut disposer d'informations plus récentes que nous, ou l'inverse.
- **Peu d'hivers.** Les données couvrent moins de trois ans : un froid exceptionnel peut être mal prévu.
- **2026 est « consolidé », pas encore « définitif ».** Les valeurs peuvent encore changer un peu. Les fichiers utilisés pour le test seront gardés tels quels.
- **Écart de RTE déjà vu.** L'étape 2 a montré l'erreur de RTE en 2025 et 2026. Notre modèle et la règle simple n'ont pas été mesurés sur ces années.

## Modifications

| Date | Règle | Changement | Raison |
|---|---|---|---|
| 28/12/2026 | R9 | Au passage à l'heure d'hiver, les **deux** heures de 2 h restent vides, et pas une seule | Le fichier n'en contient qu'une, et son étiquette est douteuse : de 2021 à 2024, sa consommation ressemble plutôt à celle de la première heure. Cela concerne une nuit par an |
