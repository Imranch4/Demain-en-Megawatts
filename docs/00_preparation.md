# Étape 0 : préparation

| Élément | Choix | Pourquoi |
|---|---|---|
| Données | Jamais sur GitHub | Lourdes et retéléchargeables |
| Secrets | Fichier `.env` local, modèle dans `.env.example` | Une clé publiée doit être considérée comme volée |
| Calcul | Databricks Free Edition | Gratuit, avec PySpark, Delta Lake et MLflow |
| Connexion à Databricks | Par le navigateur (`src/connexion.py`) | Aucun jeton à copier ni à stocker dans le projet |
| Automatisation | Airflow dans Docker, sur le PC | Databricks Free Edition limite l'accès à Internet |
| Rapport | Power BI au format `.pbip` | Fichiers texte, donc modifications visibles dans Git |

Le script `outils/verifier_poste.py` contrôle les logiciels du PC.

## Points à surveiller

- **Mémoire.** Le PC a 15,7 Go, dont 8,2 Go réservables par Docker. Airflow sera installé dans une version légère, et les autres conteneurs seront arrêtés pendant son utilisation.
- **PC éteint.** Airflow ne tourne que si le PC est allumé. Il devra rattraper les jours manqués au redémarrage.
- **PySpark.** Il s'exécute dans Databricks. Java n'est pas nécessaire sur le PC.

## Limites de Databricks Free Edition

D'après la [documentation officielle](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations), consultée le 26 décembre 2026 :

- calcul *serverless* seulement : Databricks gère les machines, on ne crée pas de cluster ;
- quota d'usage : s'il est dépassé, le calcul est coupé pour le reste de la journée, ou du mois dans les cas extrêmes ;
- un seul SQL Warehouse (le moteur qui exécute le SQL), de taille 2X-Small ;
- accès à Internet limité à quelques domaines : les fichiers sont téléchargés sur le PC, puis déposés dans Databricks ;
- usage non commercial uniquement.
