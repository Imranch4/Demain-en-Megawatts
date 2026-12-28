# Étape 6 : les données dans Databricks

```powershell
.venv\Scripts\python src\telecharger_donnees.py   # télécharge sur le PC
.venv\Scripts\python src\executer.py              # dépose et lance les 4 notebooks (environ 3 min 30)
.venv\Scripts\python outils\verifier_silver.py    # refait les calculs sans Spark et compare
```

## Ce qui a été construit

Chiffres du 28 décembre 2026.

| Couche | Notebook | Résultat |
|---|---|---|
| **Bronze** : copie fidèle | [01_bronze](../databricks/01_bronze.py) | 107 996 lignes de RTE, 315 072 lignes de météo |
| **Silver** : nettoyé | [02_silver](../databricks/02_silver.py) | 26 993 heures de consommation, 1 492 jours de calendrier, 24 lignes écartées |
| **Gold** : prêt à analyser | [03_gold](../databricks/03_gold.py) | 25 752 heures à prévoir, du 22/01/2024 au 29/12/2026 |
| **Contrôles** | [04_qualite](../databricks/04_qualite.py) | 12 contrôles réussis |

Les tables sont refaites en entier à chaque lancement. Relancer ne crée donc pas de doublon : deux lancements de suite ont donné les mêmes nombres de lignes.

Les 24 lignes écartées viennent toutes des changements d'heure (six nuits). Elles sont dans la table `rejet`, avec la raison.

## Ce que le modèle a le droit de savoir

| Variables | Sens | Connu |
|---|---|---|
| `conso_j2`, `conso_j7`, `conso_j14` | Consommation à la même heure, 2, 7 et 14 jours avant | Oui, au plus tard l'avant-veille |
| `conso_moyenne_j2` | Moyenne de l'avant-veille | Oui |
| `conso_matin_j1`, `conso_matin_j8` | Moyenne de minuit à 11 h, la veille et une semaine plus tôt | Oui, terminé à 11 h |
| `temperature`, `ensoleillement`, `nuages`, `vent` | Météo prévue 48 h avant, moyenne de 12 villes | Oui |
| `temperature_72h` | Température moyenne des trois derniers jours : les bâtiments refroidissent lentement | Oui |
| `temperature_j2`, `temperature_j7` | Température aux mêmes heures, 2 et 7 jours avant | Oui |
| `ferie`, `pont`, `veille_ferie`, `lendemain_ferie`, `vacances_a`, `b`, `c` | Calendrier | Oui, publié longtemps avant |
| `heure`, `jour_semaine`, `jour_annee` | Position dans la journée, la semaine et l'année | Oui |

La prévision de RTE est dans une autre table, `reference`. Le modèle ne la voit pas.

## Les contrôles de qualité

Si un contrôle échoue, le notebook s'arrête avec une erreur et les tâches suivantes ne partent pas.

- **Consommation :** pas d'heure en double, pas de trou récent, pas de valeur impossible.
- **Météo et calendrier :** rien d'absent, pas de température impossible.
- **Fuite, premier contrôle :** aucune consommation utilisée après 11 h la veille.
- **Fuite, deuxième contrôle, le rejeu :** pour 5 dates, on efface tout ce qui n'était pas encore connu, puis on recalcule. Le résultat doit être identique.

**Qui contrôle les contrôles ?** À chaque lancement, le notebook abîme six copies des données exprès : une heure en double, un trou, une valeur impossible, une météo vide et deux fuites. Les six erreurs sont détectées. Sinon, le traitement s'arrête.

## Vérification séparée

[verifier_silver.py](../outils/verifier_silver.py) refait les calculs avec pandas, depuis les fichiers d'origine et sans le code du traitement. Il compare toute la consommation de Silver et huit colonnes de Gold : **0 écart** ([détail](resultats/06_controle_donnees.json)).

Au premier passage, il y avait 3 écarts : au passage à l'heure d'hiver, il existe deux températures pour « 2 h ». Le traitement en faisait la moyenne, mais pas la vérification. C'est la vérification qui a été corrigée.

## À savoir

- **Changement de règle :** les deux heures de 2 h du passage à l'heure d'hiver restent vides. La raison est dans le [cahier des charges](03_cahier_des_charges.md#modifications).
- **Une heure manque** en plus des changements d'heure : le 1er janvier 2026 à minuit. Elle reste vide.
- **Deux mesures dans la même colonne :** la consommation est définitive ou consolidée jusqu'au 31 octobre 2026, puis en temps réel. La colonne `nature` indique laquelle.
- Aucune erreur de prévision n'a été calculée sur la période du test final.
