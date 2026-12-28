"""Liste des tâches du projet : (étape, titre, description, déjà faite)."""

ETAPES = {
    0: "préparation", 1: "besoin", 2: "faisabilité", 3: "cahier des charges",
    4: "architecture", 5: "organisation", 6: "données", 7: "automatisation",
    8: "modèle", 9: "évaluation", 10: "power bi", 11: "documentation",
    99: "plus tard",
}

_R = "Règles : docs/03_cahier_des_charges.md, "

TACHES = [
    (0, "Préparer le dépôt et protéger les secrets", "Voir docs/00_preparation.md.", True),
    (1, "Écrire le besoin en une page", "Voir docs/01_besoin.md.", True),
    (2, "Télécharger les données et mesurer la faisabilité", "Voir docs/02_faisabilite.md.", True),
    (3, "Fixer le périmètre et les règles de comparaison", "Voir docs/03_cahier_des_charges.md.", True),
    (4, "Dessiner l'architecture et essayer les outils", "Voir docs/04_architecture.md.", True),
    (5, "Créer le tableau et la liste des tâches", "Voir docs/05_organisation.md.", True),

    (6, "Déposer les fichiers et charger Bronze", "Copie fidèle, avec le nom du fichier et la date de dépôt.\n\nTerminé quand : le nombre de lignes est identique à celui des fichiers.", False),
    (6, "Silver : consommation par heure", _R + "R7 à R9.\n\nTerminé quand : les jours de 23 et 25 heures sont testés et chaque ligne écartée est dans la table des rejets.", False),
    (6, "Silver : météo et calendrier", _R + "R4 et R10.\n\nTerminé quand : aucune ville et aucune heure ne manque sans être signalée.", False),
    (6, "Gold : variables connues la veille à 12 h", _R + "R1 à R5.\n\nTerminé quand : un test échoue si une information postérieure à la limite est utilisée.", False),
    (6, "Contrôles de qualité qui arrêtent le traitement", "Doublons, trous, valeurs impossibles, données trop anciennes.\n\nTerminé quand : une erreur introduite exprès arrête le traitement.", False),
    (6, "Vérifier Silver par un calcul séparé", "Comparer Silver aux fichiers d'origine, sans passer par Spark.", False),

    (7, "Créer le jeton Databricks pour Airflow", "À faire par une personne. Le jeton va seulement dans .env.\n\nTerminé quand : une requête simple lancée depuis Docker répond.", False),
    (7, "Installer Airflow dans Docker, version légère", "Terminé quand : l'interface s'ouvre dans le navigateur et la mémoire utilisée est notée.", False),
    (7, "Écrire la chaîne quotidienne", "Télécharger, déposer, transformer, contrôler.\n\nTerminé quand : une exécution complète réussit.", False),
    (7, "Rattraper les jours où le PC était éteint", _R + "R6.\n\nTerminé quand : un jour sauté exprès est rattrapé, sans doublon.", False),
    (7, "Tenir 7 jours de suite sans trou", "Cible fixée à l'étape 1. Se vérifie avec le temps.", False),

    (8, "Mesurer la règle simple sur la période de réglage", _R + "R15 à R17. Novembre 2024 à octobre 2025.", False),
    (8, "Entraîner LightGBM et noter chaque essai dans MLflow", _R + "R11 à R13. Aucun essai sur la période du test final.", False),
    (8, "Construire la fourchette à 80 %", "Terminé quand : la part des heures dans la fourchette est mesurée sur la période de réglage.", False),
    (8, "Figer le modèle", _R + "R14. Réglages enregistrés dans Git avant le test final.", False),
    (8, "Prévoir demain chaque jour", "Ajouter la prévision à la chaîne Airflow. Une prévision enregistrée n'est jamais modifiée.", False),

    (9, "Lancer le test final, une seule fois", _R + "R14 à R18. Novembre 2025 à octobre 2026.", False),
    (9, "Comparer avec RTE, brut et corrigé", _R + "R19 et R20. Publier l'écart, même défavorable.", False),
    (9, "Expliquer les plus grosses erreurs", "Regarder les 10 pires jours : météo, jour férié, vacances. Distinguer ce qui est prouvé de ce qui est supposé.", False),
    (9, "Comparer le temps réel et le consolidé", "Mêmes dates, dès que RTE publie novembre 2026 en consolidé. Vérifie l'hypothèse de l'étape 2.", False),

    (10, "Power BI : données, relations et mesures", "Fichiers Parquet copiés depuis Gold.", False),
    (10, "Power BI : page Prévision de demain", "Courbe de demain, fourchette, pic de la journée, date du calcul.", False),
    (10, "Power BI : page Qualité des prévisions", "Modèle, règle simple et RTE sur les mêmes heures.", False),
    (10, "Power BI : page Analyse des erreurs", "Par heure, par mois, par type de jour, et les pires jours.", False),
    (10, "Vérifier 15 chiffres de Power BI en SQL", "Cible : 15 sur 15 identiques.", False),

    (11, "README final avec schéma, résultats et limites", "Dire que Spark n'est pas nécessaire à ce volume. Citer les sources.", False),
    (11, "Captures et vidéo de 2 minutes", "Vérifier qu'aucune information personnelle n'est visible.", False),
    (11, "Rendre le dépôt public", "Décision de l'auteur, après contrôle de tout l'historique Git.", False),

    (99, "Version 2 : les 12 régions", "Seulement si toute la version 1 fonctionne.", False),
]
