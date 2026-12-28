# Étape 2 : faisabilité

**Verdict : le projet est faisable pour la France entière**, avec trois précautions sur la météo, le changement d'heure et la comparaison avec RTE.

Chiffres mesurés le 28 décembre 2026 par `src/faisabilite.py`, détail dans [02_faisabilite.json](resultats/02_faisabilite.json).

## Les sources

| Source | Contenu | Licence | Période utile |
|---|---|---|---|
| [éCO2mix consolidé et définitif](https://odre.opendatasoft.com/explore/dataset/eco2mix-national-cons-def/) (RTE, via ODRÉ) | Consommation par demi-heure, prévision de la veille par quart d'heure | Licence Ouverte 2.0 | 2012 au 31/10/2026 |
| [éCO2mix temps réel](https://odre.opendatasoft.com/explore/dataset/eco2mix-national-tr/) (RTE, via ODRÉ) | Les mêmes colonnes, par quart d'heure | Licence Ouverte 2.0 | Depuis le 01/11/2026 |
| [Previous Runs](https://open-meteo.com/en/docs/previous-runs-api) (Open-Meteo) | Températures prévues 24 h et 48 h à l'avance, 12 villes | CC BY 4.0, lien obligatoire vers Open-Meteo ; accès gratuit non commercial | Depuis le 21/01/2024 |
| [Jours fériés](https://www.data.gouv.fr/datasets/jours-feries-en-france) | Métropole, 11 par an | Licence Ouverte 2.0 | 2024 à 2028 vérifiés |
| [Calendrier scolaire](https://www.data.gouv.fr/datasets/le-calendrier-scolaire) | Vacances des zones A, B et C | Licence Ouverte 2.0 | 2023-2024 à 2027-2028 vérifiés |

Limites gratuites : 10 000 appels par jour pour Open-Meteo, 50 000 par mois pour éCO2mix temps réel. Le projet en fait quelques-uns par jour.

## Trous dans les données (depuis décembre 2023)

- **Prévision de RTE la veille :** présente sur toutes les lignes.
- **Consommation :** une seule demi-heure vide, le 1er janvier 2026 à minuit.
- **Météo :** les prévisions à 24 h commencent le 19 janvier 2024 et celles à 48 h le 20 janvier 2024. Aucun trou ensuite.

## Trois pièges

### 1. La météo « de la veille » peut venir du futur

Chez Open-Meteo, `previous_day1` veut dire « prévu 24 h avant **l'heure visée** ». Pour demain 20 h, c'est donc une prévision de ce soir 20 h. Si on prévoit à midi, elle n'existe pas encore.

La série `previous_day2` (48 h avant) est toujours connue la veille à midi. Elle est un peu moins précise : en 2024, elle s'écarte en moyenne de 1,12 °C de la dernière prévision disponible, contre 0,73 °C à 24 h.

### 2. Le fichier contient toujours 24 heures par jour

| Jour | Durée réelle | Dans le fichier |
|---|---|---|
| Passage à l'heure d'été | 23 h | 24 h : l'heure de 2 h, qui n'existe pas, est ajoutée |
| Passage à l'heure d'hiver | 25 h | 24 h : une des deux heures de 2 h manque |

La fausse heure sera supprimée. L'heure manquante restera vide : elle ne sera pas inventée.

### 3. La prévision de RTE et la consommation finale ne se comptent pas pareil

| Comparaison | Écart moyen de RTE | Erreur moyenne de RTE |
|---|---|---|
| Avec la consommation définitive, année 2024 | -1 146 MW | 1 347 MW (2,70 %) |
| Avec le temps réel, du 01/11 au 28/12/2026 | +199 MW | 886 MW (1,51 %) |

Selon la [notice de RTE](https://assets.rte-france.com/preprod/public/2025-06/Eco2mix%20-%20Sp%C3%A9cifications%20des%20fichiers%20en%20puissance.pdf), le temps réel vient de mesures à distance, et le consolidé des compteurs. **Hypothèse :** RTE prévoit une valeur proche du temps réel, et une partie de son « erreur » vient de cette différence de comptage. Les deux périodes sont différentes, donc ce n'est pas encore prouvé.

Conséquence : battre RTE sur les données définitives, sans corriger cet écart, ne serait pas une vraie victoire. La règle de comparaison sera fixée à l'étape 3.

Le temps réel est remplacé au bout de quelques mois. Le téléchargement en garde donc une copie par jour, pour comparer plus tard les deux mesures sur les mêmes dates.

## Premier repère

En 2024, la règle simple (même heure, une semaine avant) se trompe en moyenne de **3 228 MW, soit 6,04 %**. La cible de l'étape 1, 20 % de moins, correspondrait à environ 2 580 MW sur cette année-là.

La règle simple et RTE ne sont comparés que sur 2024 : les années suivantes sont réservées à l'évaluation du modèle.

## Ce qu'on ne sait pas

- L'heure exacte à laquelle RTE publie sa prévision de la veille : aucune source officielle trouvée.
- Quel calcul météo précis se trouve derrière chaque valeur d'Open-Meteo : la documentation ne le dit pas.
