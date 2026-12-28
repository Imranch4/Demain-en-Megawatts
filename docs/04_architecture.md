# Étape 4 : architecture

```mermaid
flowchart LR
  subgraph WEB["Sources publiques"]
    R["RTE éCO2mix<br/>consommation"]
    M["Open-Meteo<br/>météo prévue"]
    C["data.gouv.fr<br/>fériés, vacances"]
  end
  subgraph PC["Mon ordinateur"]
    A["Airflow dans Docker<br/>chaque jour après 12 h"]
    F["Fichiers Parquet"]
    P["Power BI<br/>3 pages"]
  end
  subgraph DB["Databricks Free Edition"]
    V["Volume<br/>fichiers déposés"]
    B["BRONZE<br/>brut"]
    S["SILVER<br/>nettoyé"]
    G["GOLD<br/>prêt à analyser"]
    L["LightGBM"]
    ML["MLflow<br/>journal des essais"]
  end
  R --> A
  M --> A
  C --> A
  A -->|"dépose et lance"| V --> B --> S --> G
  G --> L -->|"prévisions"| G
  L --> ML
  G --> F --> P
```

GitHub garde le code et la documentation. GitHub Actions lance les tests à chaque modification.

## Le rôle de chaque outil

| Outil | Rôle | Pourquoi lui |
|---|---|---|
| **Python** | Télécharger les données et écrire les règles testées | Databricks Free Edition limite l'accès à Internet : le téléchargement se fait sur le PC |
| **Airflow** | Lancer les tâches dans l'ordre, chaque jour, et réessayer en cas d'échec | Il montre quelle tâche a échoué et rattrape les jours manqués |
| **Docker** | Faire tourner Airflow dans une boîte isolée | Airflow ne s'installe pas directement sur Windows |
| **Databricks et PySpark** | Transformer les données | Même code pour un petit ou un très gros volume |
| **Delta Lake** | Format des tables | Garde l'historique et évite les tables à moitié écrites |
| **SQL** | Contrôles de qualité et chiffres de référence | Permet de vérifier Power BI par un autre calcul |
| **LightGBM** | Prévoir la consommation | Rapide, et adapté aux tableaux de données |
| **MLflow** | Noter chaque essai : réglages et erreur | On peut retrouver comment un résultat a été obtenu |
| **Power BI** | Montrer les résultats à l'analyste | Format `.pbip`, suivi dans Git |

**Spark est-il nécessaire ?** Non. Il y a environ 26 000 heures d'historique, et un PC suffirait. PySpark est utilisé pour travailler comme sur une plateforme d'entreprise.

## Les tables

Elles sont rangées dans trois schémas (des dossiers de tables) : `megawatts_bronze`, `megawatts_silver` et `megawatts_gold`.

| Couche | Table | Une ligne = |
|---|---|---|
| Bronze | `eco2mix` | une ligne du fichier de RTE, avec le nom du fichier et la date de dépôt |
| Bronze | `meteo` | une ville et une heure, avec la date de dépôt |
| Bronze | `jours_feries`, `vacances` | une ligne du fichier d'origine |
| Silver | `consommation_heure` | une heure et une nature (temps réel, consolidé, définitif) |
| Silver | `meteo_heure` | une ville et une heure |
| Silver | `calendrier_jour` | un jour : férié, pont, vacances par zone |
| Silver | `rejet` | une ligne écartée, avec la raison |
| Gold | `variables_modele` | une heure à prévoir, avec seulement ce qui était connu la veille à 12 h |
| Gold | `prevision` | une heure, une méthode et une date de calcul |
| Gold | `suivi_erreur` | une heure et une méthode : prévu, réel, écart |
| Gold | `dim_date`, `dim_heure` | un jour, une heure de la journée |
| Gold | `controle_qualite` | un contrôle et son résultat |

Deux choix à retenir :

- **Une prévision enregistrée n'est jamais modifiée.** Un nouveau calcul ajoute une ligne. On ne peut donc pas embellir le passé.
- **Le temps réel et le consolidé sont gardés tous les deux.** On pourra mesurer leur différence sur les mêmes dates.

## La journée type

1. **Après 12 h**, Airflow télécharge les nouvelles données.
2. Il dépose les fichiers dans Databricks.
3. Databricks met à jour Bronze, Silver et Gold.
4. Les contrôles de qualité passent. **Si l'un d'eux échoue, tout s'arrête** : mieux vaut aucune prévision qu'une prévision fausse.
5. Le modèle prévoit les heures du lendemain.
6. Les résultats sont copiés sur le PC pour Power BI.

Si le PC était éteint à 12 h, le calcul part plus tard. Il se limite aux informations permises à 12 h (règle R6).

## Les accès

- Depuis le PC, la connexion à Databricks se fait par le navigateur.
- Airflow ne peut pas ouvrir de navigateur. Il utilisera un jeton Databricks (une clé d'accès), créé à l'étape 7 et rangé dans `.env`.

## Ce qui a été vérifié

| Point | Résultat |
|---|---|
| Connexion du PC à Databricks, requête SQL | Fonctionne |
| LightGBM et MLflow dans Databricks | Fonctionnent (essai du 28 décembre 2026 : Python 3.11, Spark 4.2.0, LightGBM 4.7.0, MLflow 2.11.4) |
| Réglage nécessaire | Donner les adresses à MLflow à la main (`databricks` et `databricks-uc`), sinon l'enregistrement échoue |
| Airflow | Version 3.4.1 disponible, image légère d'environ 300 Mo compressée. **Pas encore essayé** sur ce PC |
| Jeton Databricks pour Airflow | **Pas encore essayé** |
