# Périmètre et suite

Ce que le projet couvre, comment lire ses résultats, et ce qui vient ensuite.

## Ce que le projet couvre

- **La France entière**, heure par heure, pour le lendemain. Les 12 régions sont prévues pour une version 2. Elle ne remplace pas une prévision officielle.
- **Une chaîne quotidienne sur un PC.** S'il est éteint à 12 h 15, la prévision part plus tard, et le rapport l'écrit.
- **Un rapport Power BI** montré par la vidéo et les captures. Selon la langue de Power BI, les pourcentages s'affichent avec un point ou une virgule.

## Comment lire les résultats

| Sujet | À savoir |
|---|---|
| Données du test | Il rejoue le passé avec la consommation corrigée par RTE. Chaque jour, le modèle reçoit du temps réel, un peu différent : le test peut donc être un peu optimiste. Le suivi quotidien montrera l'effet. |
| Année 2026 | Ses valeurs sont « consolidées », pas encore « définitives » : elles peuvent changer un peu. Les fichiers du test sont gardés tels quels. |
| Comparaison avec RTE | « RTE corrigé » est un calcul du projet, pas un chiffre publié par RTE. Il n'est pas encore calculé pour le suivi réel. L'heure de la prévision de RTE n'est pas connue. Son erreur de 2025 et 2026 avait été vue avant le test, mais pas celle du modèle. |
| Grand froid et jours fériés | La météo prévue 48 heures avant existe depuis janvier 2024 : le modèle a vu peu d'hivers. La fourchette contient la vraie valeur 66 fois sur 100 sous 2 °C, et 65 fois sur 100 les jours fériés. |
| Plus grosses erreurs | Les 24 et 25 décembre, le 1er mai et le retour des vacances de janvier. |

## La suite

1. Obtenir sept jours de suivi réel de suite, sans trou. La première prévision est celle du 29 décembre 2026.
2. Comparer le temps réel et les valeurs consolidées, quand RTE aura publié novembre 2026.
3. Apprendre sur davantage d'hivers, puis prévoir les régions.
