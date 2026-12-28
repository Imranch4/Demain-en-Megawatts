# Étape 7 : automatisation avec Airflow

Chaque jour à **12 h 15**, Airflow lance huit tâches dans l'ordre. Une tâche ne part que si la précédente a réussi.

```mermaid
flowchart LR
  A[telecharger] --> B[deposer] --> C[bronze] --> D[silver] --> E[gold] --> F[qualite] --> G[prevision] --> H[exporter]
```

## Démarrer

```powershell
docker compose up -d --build    # la première fois, compter quelques minutes
```

Puis ouvrir <http://127.0.0.1:8080>. Pour arrêter : `docker compose stop`.

Il faut un jeton Databricks dans `.env` (`DATABRICKS_TOKEN`). Il expire : après cette date, la tâche `deposer` échouera et il faudra en créer un nouveau.

## Les choix

| Choix | Raison |
|---|---|
| Un seul conteneur, base SQLite | Le PC a peu de mémoire. Suffisant pour une chaîne par jour, pas pour une entreprise |
| 12 h 15 et pas 12 h | La consommation de 10 h à 11 h doit être publiée |
| Si RTE est en retard | `telecharger` échoue exprès, puis réessaie toutes les 10 minutes, 4 fois |
| Page sans mot de passe | Elle n'est ouverte que sur ce PC (`127.0.0.1`), pas sur le réseau |
| Le code est partagé avec le PC | Airflow utilise les mêmes fichiers `src/` : rien n'est écrit deux fois |

La tâche `prevision` a été ajoutée à l'étape 8, et `exporter` (copie des données pour Power BI) à l'étape 10. Les tests ci-dessous ont été faits avec les six premières.

## Ce qui a été testé (28 décembre 2026)

| Test | Résultat |
|---|---|
| Exécution complète, lancée par Airflow | Réussie en 4 minutes |
| Mémoire utilisée | Environ 1,1 Go |
| Airflow arrêté pendant deux horaires de suite, puis relancé | Les deux exécutions sont parties toutes seules et ont réussi |
| Doublons après ces relances | Aucun : 25 752 heures, toutes différentes |
| Vérification séparée après ces relances | 0 écart |
| Notebook qui échoue exprès | L'échec est bien vu ; dans la chaîne, il bloque les tâches suivantes |

L'arrêt testé a duré quelques minutes, avec des horaires d'essai rapprochés. Un arrêt de plusieurs jours n'a pas encore été observé.

Après une absence, Airflow lance au plus deux exécutions, pas une par jour manqué. C'est suffisant, car chaque exécution recharge tout l'historique.

## Ce qui reste à prouver

La cible de l'étape 1 est de **7 jours de suite sans trou**. Elle demande du temps : la table `controle_qualite` garde la date de chaque passage et permettra de le vérifier.

Limite : si le PC ou Docker est éteint, rien ne tourne. La chaîne reprend au prochain démarrage de Docker.
