"""Écrit tout le projet Power BI (modèle TMDL et 3 pages PBIR) à partir de ce fichier.

    python outils/creer_powerbi.py       (Power BI Desktop FERMÉ, sinon il écrasera ces fichiers)

Le modèle lit les fichiers Parquet créés par src/exporter_power_bi.py.
"""
import json
import uuid
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent.parent / "powerbi"
NOM = "Demain en Megawatts"
RAPPORT, MODELE = DOSSIER / f"{NOM}.Report", DOSSIER / f"{NOM}.SemanticModel"
SCHEMAS = "https://developer.microsoft.com/json-schemas/fabric"
THEME = "Fluent2-CY26SU12"
SOURCE = "C:\\Users\\Public\\demain-en-megawatts"
NOTE = "Sources : RTE éCO2mix via ODRÉ (Licence Ouverte 2.0) ; Weather data by Open-Meteo.com (CC BY 4.0) ; data.gouv.fr. Projet personnel, sans lien officiel avec RTE."
BLEU, ROUGE, GRIS, VERT, ORANGE = "#1F4E79", "#C0392B", "#8A94A3", "#3C8D5A", "#E07B39"


def identifiant(*morceaux: str) -> str:
    """Toujours le même pour le même objet : Git ne montre que les vrais changements."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "demain-en-megawatts/" + "/".join(morceaux)))


# ------------------------------------------------------------ Le modèle

T, E, D, J, B = "string", "int64", "double", "dateTime", "boolean"
ENTIER, POURCENT, DATE = "# ##0", "0.0 %;-0.0 %;0.0 %", "dd/mm/yyyy"
SIGNE = "+0;-0;0"


def par_methode(nom: str) -> str:
    return f"CALCULATE ( [Erreur moyenne], REMOVEFILTERS ( 'Méthodes' ), 'Méthodes'[methode] = \"{nom}\" )"


# table Power BI : (fichier, {colonne: type}, [(mesure, DAX, format, explication)])
TABLES = {
    "Périodes": ("periodes", {"periode": T, "ordre": E}, []),
    "Méthodes": ("methodes", {"methode": T, "ordre": E}, []),
    "Heures": ("heures", {"heure": E, "libelle": T}, []),
    "Jours": ("jours", {"date": J, "mois": T, "type_jour": T, "type_jour_j7": T, "vacances": T}, []),
    "Erreurs": ("erreurs", {"periode": T, "date": J, "heure": E, "temperature_classe": T, "temperature_ordre": E, "methode": T,
                            "erreur": D, "ecart": D, "erreur_pct": D, "dans_fourchette": D}, [
        ("Erreur moyenne", "AVERAGE ( Erreurs[erreur] )", ENTIER, "En MW : écart moyen entre prévu et réel, sans le signe (R16)."),
        ("Erreur du modèle", par_methode("Notre modèle"), ENTIER, "En MW, pour notre modèle."),
        ("Erreur de la règle simple", par_methode("Règle simple"), ENTIER, "En MW : même heure, une semaine avant (R15)."),
        ("Erreur de RTE brut", par_methode("RTE brut"), ENTIER, "En MW : prévision de RTE telle que publiée la veille."),
        ("Erreur de RTE corrigé", par_methode("RTE corrigé"), ENTIER, "En MW : RTE moins son écart habituel (R19). Pas encore calculé pour le suivi réel."),
        ("Erreur du modèle en %", "CALCULATE ( AVERAGE ( Erreurs[erreur_pct] ), REMOVEFILTERS ( 'Méthodes' ), 'Méthodes'[methode] = \"Notre modèle\" )", "0.00 %", "Erreur divisée par la consommation réelle."),
        ("Baisse face à la règle simple", "1 - DIVIDE ( [Erreur du modèle], [Erreur de la règle simple] )", POURCENT, "Cible : au moins 20 % (étape 1)."),
        ("Écart face à RTE corrigé", "DIVIDE ( [Erreur du modèle], [Erreur de RTE corrigé] ) - 1", "+0.0 %;-0.0 %;0.0 %", "Positif : notre modèle se trompe plus que RTE corrigé (R20)."),
        ("Part dans la fourchette", "AVERAGE ( Erreurs[dans_fourchette] )", POURCENT, "Heures où la vraie valeur est dans la fourchette à 80 %. Cible : 75 à 85 %."),
        ("Écart signé du modèle", "CALCULATE ( AVERAGE ( Erreurs[ecart] ), REMOVEFILTERS ( 'Méthodes' ), 'Méthodes'[methode] = \"Notre modèle\" )", SIGNE, "Positif : prévu trop haut. Négatif : prévu trop bas."),
        ("Heures notées", "CALCULATE ( COUNTROWS ( Erreurs ), REMOVEFILTERS ( 'Méthodes' ), 'Méthodes'[methode] = \"Notre modèle\" )", ENTIER, "Heures où toutes les valeurs sont connues (R17)."),
    ]),
    "Journées": ("journees", {"periode": T, "date": J, "erreur": D, "ecart": D, "rte": D, "temperature": D, "temperature_j7": D, "rang": E, "sens": T}, [
        ("Pire journée", "MAX ( 'Journées'[erreur] )", ENTIER, "Erreur moyenne du jour où le modèle s'est le plus trompé, en MW."),
    ]),
    "Demain": ("demain", {"date": J, "ordre": E, "heure": T, "prevision": D, "bas": D, "haut": D, "rte": D, "semaine_avant": D, "temperature": D, "en_retard": T, "calcule_le": T}, [
        ("Prévision", "AVERAGE ( Demain[prevision] )", ENTIER, "Consommation prévue par notre modèle, en MW."),
        ("Bas de la fourchette", "AVERAGE ( Demain[bas] )", ENTIER, "Fourchette à 80 %."),
        ("Haut de la fourchette", "AVERAGE ( Demain[haut] )", ENTIER, "Fourchette à 80 %."),
        ("Prévision de RTE", "AVERAGE ( Demain[rte] )", ENTIER, "Publiée la veille, telle quelle."),
        ("Semaine d'avant", "AVERAGE ( Demain[semaine_avant] )", ENTIER, "Consommation réelle à la même heure, 7 jours avant."),
        ("Jour prévu", "FORMAT ( MAX ( Demain[date] ), \"dd/MM/yyyy\" )", None, "Date de la dernière prévision enregistrée."),
        ("Pic prévu", "MAX ( Demain[prevision] )", ENTIER, "Heure la plus chargée, en MW."),
        ("Heure du pic", "MAXX ( TOPN ( 1, Demain, Demain[prevision], DESC ), Demain[heure] )", None, "Heure de Paris."),
        ("Creux prévu", "MIN ( Demain[prevision] )", ENTIER, "Heure la moins chargée, en MW."),
        ("Marge à prévoir", "AVERAGEX ( Demain, Demain[haut] - Demain[prevision] )", "± # ##0", "Demi-largeur de la fourchette à 80 %, en MW."),
        ("Calculée le", "MAX ( Demain[calcule_le] ) & \" (\" & LOWER ( MAX ( Demain[en_retard] ) ) & \")\"", None, "En retard : calculée après 13 h la veille, avec les seules informations permises à 12 h (R6)."),
    ]),
}
RELATIONS = [("Erreurs.periode", "Périodes.periode"), ("Erreurs.methode", "Méthodes.methode"), ("Erreurs.heure", "Heures.heure"), ("Erreurs.date", "Jours.date"),
             ("Journées.periode", "Périodes.periode"), ("Journées.date", "Jours.date")]
CLES = {"Périodes": "periode", "Méthodes": "methode", "Heures": "heure", "Jours": "date"}
TRI = {("Périodes", "periode"): "ordre", ("Méthodes", "methode"): "ordre", ("Heures", "libelle"): "heure", ("Erreurs", "temperature_classe"): "temperature_ordre", ("Demain", "heure"): "ordre"}


def nom_tmdl(nom: str) -> str:
    return nom if nom.isidentifier() and nom.isascii() else "'" + nom.replace("'", "''") + "'"


def table_tmdl(nom: str) -> str:
    source, colonnes, mesures = TABLES[nom]
    l = [f"table {nom_tmdl(nom)}", f"\tlineageTag: {identifiant(nom)}", ""]
    for m, dax, forme, aide in mesures:
        l += [f"\t/// {aide}", f"\tmeasure {nom_tmdl(m)} = {dax}"] + ([f"\t\tformatString: {forme}"] if forme else []) + [f"\t\tlineageTag: {identifiant(nom, 'mesure', m)}", ""]
    for c, type_ in colonnes.items():
        l += [f"\tcolumn {c}", f"\t\tdataType: {type_}"] + (["\t\tisKey"] if CLES.get(nom) == c else [])
        l += {E: ["\t\tformatString: 0"], J: [f"\t\tformatString: {DATE}"], D: [f"\t\tformatString: {POURCENT if c in ('erreur_pct', 'dans_fourchette') else '#,0.0' if c.startswith('temperature') else ENTIER}"]}.get(type_, [])
        l += [f"\t\tlineageTag: {identifiant(nom, c)}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: {c}"]
        l += [f"\t\tsortByColumn: {TRI[nom, c]}"] if (nom, c) in TRI else []
        l += ["", "\t\tannotation SummarizationSetBy = User"] + (["", "\t\tannotation UnderlyingDateTimeDataType = Date"] if type_ == J else []) + [""]
    l += [f"\tpartition {source} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet",
          f'\t\t\t\t    Source = Parquet.Document(File.Contents(Dossier & "\\{source}.parquet"))', "\t\t\t\tin", "\t\t\t\t    Source", "",
          "\tannotation PBI_ResultType = Table", ""]
    return "\n".join(l)


def ecrire(chemin: Path, contenu) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    texte = contenu if isinstance(contenu, str) else json.dumps(contenu, ensure_ascii=False, indent=2) + "\n"
    chemin.write_text(texte, encoding="utf-8", newline="\n")


def plateforme(genre: str) -> dict:
    return {"$schema": f"{SCHEMAS}/gitIntegration/platformProperties/2.0.0/schema.json", "metadata": {"type": genre, "displayName": NOM},
            "config": {"version": "2.0", "logicalId": identifiant(genre)}}


def ecrire_modele() -> None:
    d = MODELE / "definition"
    ecrire(MODELE / ".platform", plateforme("SemanticModel"))
    ecrire(MODELE / "definition.pbism", {"version": "4.2", "settings": {}})
    ecrire(d / "database.tmdl", "database\n\tcompatibilityLevel: 1606\n")
    ordre = json.dumps(["Dossier", *(t[0] for t in TABLES.values())], ensure_ascii=False)
    ecrire(d / "model.tmdl", "\n".join([
        "model Model", "\tculture: fr-FR", "\tdefaultPowerBIDataSourceVersion: powerBI_V3", "\tsourceQueryCulture: fr-FR", "\tdataAccessOptions",
        "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "", "annotation __PBI_TimeIntelligenceEnabled = 0", "", f"annotation PBI_QueryOrder = {ordre}", "",
        *(f"ref table {nom_tmdl(t)}" for t in TABLES), ""]))
    ecrire(d / "expressions.tmdl", "\n".join([
        "/// Dossier des fichiers Parquet. À changer ici si le rapport est ouvert sur un autre PC.",
        f'expression Dossier = "{SOURCE}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        f"\tlineageTag: {identifiant('Dossier')}", "", "\tannotation PBI_ResultType = Text", ""]))
    for t in TABLES:
        ecrire(d / "tables" / f"{t}.tmdl", table_tmdl(t))
    cle = lambda x: ".".join(nom_tmdl(m) for m in x.split("."))
    ecrire(d / "relationships.tmdl", "\n".join(f"relationship {identifiant(a, b)}\n\tfromColumn: {cle(a)}\n\ttoColumn: {cle(b)}\n" for a, b in RELATIONS))


# ------------------------------------------------------------ Les visuels

def lit(v: str) -> dict:
    return {"expr": {"Literal": {"Value": v}}}


def txt(v: str) -> dict:
    return lit("'" + v.replace("'", "''") + "'")


def couleur(c: str) -> dict:
    return {"solid": {"color": txt(c)}}


def champ(genre: str, table: str, nom: str, affiche: str | None) -> dict:
    connus = [m[0] for m in TABLES[table][2]] if genre == "Measure" else TABLES[table][1]
    assert nom in connus, f"{table}[{nom}] n'existe pas"
    return {"field": {genre: {"Expression": {"SourceRef": {"Entity": table}}, "Property": nom}},
            "queryRef": f"{table}.{nom}", "nativeQueryRef": nom} | ({"displayName": affiche} if affiche else {})


def mes(table: str, nom: str, affiche: str | None = None) -> dict:
    return champ("Measure", table, nom, affiche)


def col(table: str, nom: str, affiche: str | None = None) -> dict:
    return champ("Column", table, nom, affiche)


def visuel(genre: str, roles: dict, titre: str | None = None, tri: tuple | None = None, objets: dict | None = None) -> dict:
    q = {"queryState": {r: {"projections": [p | ({"active": True} if "Column" in p["field"] and r in ("Category", "Values") and genre != "tableEx" else {})
                                            for p in ps]} for r, ps in roles.items()}}
    if tri:
        q["sortDefinition"] = {"sort": [{"field": tri[0]["field"], "direction": tri[1]}], "isDefaultSort": False}
    v = {"visualType": genre, "query": q, "drillFilterOtherVisuals": True} | ({"objects": objets} if objets else {})
    if titre:
        v["visualContainerObjects"] = {"title": [{"properties": {"show": lit("true"), "text": txt(titre)}}], "subTitle": [{"properties": {"show": lit("false")}}]}
    return v


def carte(table: str, mesure: str, affiche: str | None = None) -> dict:
    # Unité « 1 » : sinon Power BI écrit 1K au lieu de 1 098.
    return visuel("cardVisual", {"Data": [mes(table, mesure, affiche)]}, objets={"value": [{"properties": {"labelDisplayUnits": lit("1D")}, "selector": {"id": "default"}}]})


def condition(table: str, nom: str, valeurs: list[str]) -> dict:
    return {"Version": 2, "From": [{"Name": "f", "Entity": table, "Type": 0}], "Where": [{"Condition": {"In": {
        "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": nom}}], "Values": [[{"Literal": {"Value": v}}] for v in valeurs]}}}]}


def filtre(table: str, nom: str, valeurs: list[str]) -> dict:
    return {"name": identifiant("filtre", table, nom, *valeurs).replace("-", "")[:20], "type": "Categorical",
            "field": col(table, nom)["field"], "filter": condition(table, nom, valeurs)}


def liste(table: str, nom: str, entete: str, choix: str | None = None, deroulante: bool = False, recherche: bool = False, groupe: str | None = None) -> dict:
    """Avec `choix`, une seule valeur à la fois, et celle-ci est choisie à l'ouverture."""
    objets = {"data": [{"properties": {"mode": txt("Dropdown" if deroulante else "Basic")}}], "header": [{"properties": {"text": txt(entete)}}]}
    general = {}
    if choix:
        objets["selection"] = [{"properties": {"singleSelect": lit("true"), "strictSingleSelect": lit("true")}}]
        general["filter"] = {"filter": condition(table, nom, [choix])}
    if recherche:
        general["selfFilterEnabled"] = lit("true")
    if general:
        objets["general"] = [{"properties": general}]
    v = visuel("slicer", {"Values": [col(table, nom)]}, objets=objets)
    return v | ({"syncGroup": {"groupName": groupe, "fieldChanges": True, "filterChanges": True}} if groupe else {})


def tableau(colonnes: list[tuple[dict, int]], titre: str, tri: tuple | None = None, taille: int = 12) -> dict:
    """Chaque colonne a sa largeur : les textes longs passent à la ligne au lieu d'être coupés."""
    police = lambda: {"fontSize": lit(f"{taille}D"), "wordWrap": lit("true")}
    return visuel("tableEx", {"Values": [c for c, _ in colonnes]}, titre, tri, {
        "values": [{"properties": police()}], "columnHeaders": [{"properties": police() | {"autoSizeColumnWidth": lit("false")}}],
        "total": [{"properties": {"totals": lit("false")}}],
        "columnWidth": [{"properties": {"value": lit(f"{largeur}D")}, "selector": {"metadata": c["queryRef"]}} for c, largeur in colonnes]})


def note(t: str, taille: int = 11, gras: bool = False) -> dict:
    style = {"fontSize": f"{taille}pt", "color": BLEU if gras else "#4A5564"} | ({"fontWeight": "bold"} if gras else {})
    cache = {"visualContainerObjects": {"background": [{"properties": {"show": lit("false")}}], "border": [{"properties": {"show": lit("false")}}]}}
    return {"visualType": "textbox", "drillFilterOtherVisuals": True, "objects": {"general": [{"properties": {"paragraphs": [
        {"textRuns": [{"value": x, "textStyle": style}]} for x in t.split("\n")]}}]}} | cache


def teintes(paires: list[tuple[dict, str]], etiquettes: bool = False, depart: str | None = None) -> dict:
    """Couleur de chaque courbe ou barre, et axe des dates resserré."""
    o = {"dataPoint": [{"properties": {"fill": couleur(c)}, "selector": {"metadata": p["queryRef"]}} for p, c in paires]}
    if etiquettes:
        o["labels"] = [{"properties": {"show": lit("true"), "labelDisplayUnits": lit("1D")}}]
    o["valueAxis"] = [{"properties": {"labelDisplayUnits": lit("1D")} | ({"start": lit(depart)} if depart else {})}]
    return o


# ------------------------------------------------------------ Les pages : (nom, x, y, largeur, hauteur, visuel, filtres)

def bandeau(titre: str) -> tuple:
    return ("titre", 24, 14, 1500, 62, note(titre, 24, True))


def bas(t: str) -> tuple:
    return ("bas", 24, 1008, 1872, 66, note(f"{t}\n{NOTE}"))


def cartes(x: int, largeur: int, contenu: list[tuple]) -> list:
    pas = largeur / len(contenu)
    return [(f"carte{i}", round(x + i * pas), 90, round(pas) - 14, 124, carte(*c)) for i, c in enumerate(contenu)]


def choix_periode() -> tuple:
    return ("periode", 1540, 14, 356, 70, liste("Périodes", "periode", "Période", "'Test final'", deroulante=True, groupe="periode"))


def courbes(paires: list[tuple[dict, str, int, str]]) -> dict:
    """Couleur, épaisseur et style de chaque courbe."""
    return teintes([(p, c) for p, c, _, _ in paires]) | {"lineStyles": [
        {"properties": {"strokeWidth": lit(f"{e}L"), "lineStyle": txt(st), "lineChartType": txt("linear")}, "selector": {"metadata": p["queryRef"]}} for p, _, e, st in paires]}


def page_demain() -> list:
    prevu, bas_, haut = mes("Demain", "Prévision", "Notre prévision"), mes("Demain", "Bas de la fourchette"), mes("Demain", "Haut de la fourchette")
    rte, avant = mes("Demain", "Prévision de RTE", "RTE (brut)"), mes("Demain", "Semaine d'avant")
    return [
        bandeau("Prévision de demain : combien d'électricité la France va-t-elle consommer ?"),
        *cartes(24, 1886, [("Demain", "Jour prévu"), ("Demain", "Pic prévu", "Pic prévu (MW)"), ("Demain", "Heure du pic"), ("Demain", "Creux prévu", "Creux prévu (MW)"), ("Demain", "Marge à prévoir", "Marge à prévoir (MW)")]),
        ("courbe", 24, 228, 1872, 500, visuel("lineChart", {"Category": [col("Demain", "heure", "Heure de Paris")], "Y": [prevu, bas_, haut, rte, avant]},
                                              "Consommation prévue heure par heure, en MW", (col("Demain", "heure"), "Ascending"),
                                              courbes([(prevu, BLEU, 5, "solid"), (bas_, "#7FA3C7", 2, "dashed"), (haut, "#7FA3C7", 2, "dashed"), (rte, ORANGE, 3, "solid"), (avant, GRIS, 2, "dotted")]))),
        ("lecture", 24, 742, 930, 252, note(
            "Comment lire cette page\n"
            "• La vraie consommation doit tomber entre les deux courbes en pointillés environ 8 heures sur 10.\n"
            "• Prendre une marge plus grande s'il fait moins de 2 °C ou si c'est un jour férié : la fourchette y est trop étroite.\n"
            "• La courbe de RTE est souvent plus basse : elle ne semble pas compter la consommation de la même façon.", 14)),
        ("calcul", 968, 742, 460, 252, carte("Demain", "Calculée le", "Prévision calculée le")),
        ("temperature", 1442, 742, 454, 252, tableau([(col("Demain", "heure", "Heure"), 110), (mes("Demain", "Prévision", "Prévu (MW)"), 150), (col("Demain", "temperature", "Temp. (°C)"), 130)],
                                                     "Détail par heure", (col("Demain", "heure"), "Ascending"))),
        bas("Informations utilisées : consommation connue la veille à 11 h, météo prévue 48 h avant, calendrier. Température : moyenne de 12 grandes villes."),
    ]


def page_qualite() -> list:
    m, s_, rb, rc = (mes("Erreurs", n, a) for n, a in (("Erreur du modèle", "Notre modèle"), ("Erreur de la règle simple", "Règle simple"), ("Erreur de RTE brut", "RTE brut"), ("Erreur de RTE corrigé", "RTE corrigé")))
    return [
        bandeau("Qualité des prévisions : peut-on s'y fier ?"),
        choix_periode(),
        *cartes(24, 1886, [("Erreurs", "Erreur du modèle", "Erreur du modèle (MW)"), ("Erreurs", "Erreur du modèle en %"), ("Erreurs", "Baisse face à la règle simple"), ("Erreurs", "Écart face à RTE corrigé"), ("Erreurs", "Part dans la fourchette")]),
        ("mois", 24, 228, 1240, 420, visuel("lineChart", {"Category": [col("Jours", "mois", "Mois")], "Y": [m, s_, rb, rc]}, "Erreur moyenne par mois, en MW (plus bas = mieux)", (col("Jours", "mois"), "Ascending"),
                                            courbes([(m, BLEU, 5, "solid"), (s_, GRIS, 2, "solid"), (rb, "#F0B48A", 2, "dashed"), (rc, ORANGE, 3, "solid")]))),
        ("methodes", 1278, 228, 618, 420, visuel("clusteredBarChart", {"Category": [col("Méthodes", "methode", "Méthode")], "Y": [mes("Erreurs", "Erreur moyenne")]}, "Erreur moyenne par méthode, en MW",
                                                (col("Méthodes", "methode"), "Ascending"), teintes([(mes("Erreurs", "Erreur moyenne"), BLEU)], True))),
        ("dedans", 24, 662, 930, 332, visuel("clusteredColumnChart", {"Category": [col("Jours", "mois", "Mois")], "Y": [mes("Erreurs", "Part dans la fourchette")]},
                                             "Part des heures dans la fourchette (objectif : 80 %)", (col("Jours", "mois"), "Ascending"), teintes([(mes("Erreurs", "Part dans la fourchette"), BLEU)], True))),
        ("lecture", 968, 662, 928, 332, note(
            "Comment lire cette page\n"
            "• Test final : novembre 2025 à octobre 2026, une année jamais utilisée pour construire le modèle. C'est le résultat à retenir.\n"
            "• Réglage : l'année qui a servi à choisir le modèle. Ses chiffres sont un peu optimistes.\n"
            "• Suivi réel : les vraies prévisions de chaque jour, depuis le 29 décembre 2026, comparées au temps réel de RTE.\n"
            "• RTE corrigé : sa prévision, moins son écart habituel avec la consommation finale. C'est la comparaison juste. RTE y reste meilleur que notre modèle.", 14)),
        bas("Toutes les méthodes sont notées sur les mêmes heures. RTE corrigé n'est pas encore calculé pour le suivi réel."),
    ]


def page_erreurs() -> list:
    m, rc = mes("Erreurs", "Erreur du modèle", "Notre modèle"), mes("Erreurs", "Erreur de RTE corrigé", "RTE corrigé")
    deux = lambda: teintes([(m, BLEU), (rc, ORANGE)], True)
    return [
        bandeau("Analyse des erreurs : quand faut-il se méfier ?"),
        choix_periode(),
        *cartes(24, 1886, [("Erreurs", "Erreur du modèle", "Erreur du modèle (MW)"), ("Journées", "Pire journée", "Pire journée (MW)"), ("Erreurs", "Écart signé du modèle", "Écart signé (MW)"), ("Erreurs", "Heures notées")]),
        ("temperature", 24, 228, 620, 350, visuel("clusteredColumnChart", {"Category": [col("Erreurs", "temperature_classe", "Température prévue")], "Y": [m, rc]}, "Erreur selon la température, en MW",
                                                 (col("Erreurs", "temperature_classe"), "Ascending"), deux())),
        ("type", 658, 228, 520, 350, visuel("clusteredColumnChart", {"Category": [col("Jours", "type_jour", "Type de jour")], "Y": [m, rc]}, "Erreur selon le type de jour, en MW", (m, "Descending"), deux())),
        ("heure", 1192, 228, 704, 350, visuel("lineChart", {"Category": [col("Heures", "libelle", "Heure")], "Y": [m, rc]}, "Erreur selon l'heure, en MW", (col("Heures", "libelle"), "Ascending"),
                                             courbes([(m, BLEU, 4, "solid"), (rc, ORANGE, 3, "solid")]))),
        ("pires", 24, 592, 1240, 402, tableau([
            (col("Journées", "date", "Date"), 130), (col("Journées", "erreur", "Erreur (MW)"), 130), (col("Journées", "sens", "Prévu"), 100), (col("Journées", "rte", "RTE corrigé (MW)"), 160),
            (col("Journées", "temperature", "Temp. (°C)"), 110), (col("Journées", "temperature_j7", "Temp. 7 j avant"), 140), (col("Jours", "type_jour", "Jour"), 120), (col("Jours", "type_jour_j7", "Jour 7 j avant"), 150), (col("Jours", "vacances", "Vacances"), 100)],
            "Les 10 pires journées", (col("Journées", "erreur"), "Descending"), 10), [filtre("Journées", "rang", [f"{n}L" for n in range(1, 11)])]),
        ("lecture", 1278, 592, 618, 402, note(
            "Ce qu'on voit au test final\n"
            "• Le froid est la première faiblesse : sous 2 °C, l'erreur double.\n"
            "• Les jours fériés sont mal prévus.\n"
            "• Le modèle part de la semaine d'avant. Il est piégé quand elle était inhabituelle : vacances de Noël, jour férié, changement brusque de température.\n"
            "• Au-dessus de 15 °C, il fait à peu près aussi bien que RTE corrigé.\n"
            "Les chiffres sont mesurés. Les causes sont des hypothèses.", 14)),
        bas("Écart signé : positif = prévu trop haut, négatif = prévu trop bas. Température : prévue 48 h avant, moyenne de 12 villes. Le tableau montre des moyennes par jour."),
    ]


# page : (titre, contenu, [(source, cible) sans filtre entre eux])
PAGES = {"demain": ("Prévision de demain", page_demain, []), "qualite": ("Qualité des prévisions", page_qualite, []), "erreurs": ("Analyse des erreurs", page_erreurs, [])}


def ecrire_pages() -> None:
    ecrire(DOSSIER / f"{NOM}.pbip", {"version": "1.0", "artifacts": [{"report": {"path": f"{NOM}.Report"}}], "settings": {"enableAutoRecovery": True}})
    ecrire(RAPPORT / ".platform", plateforme("Report"))
    ecrire(RAPPORT / "definition.pbir", {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{NOM}.SemanticModel"}}})
    ecrire(RAPPORT / "StaticResources" / "RegisteredResources" / "Megawatts.json", {
        "name": "Megawatts", "dataColors": [BLEU, ORANGE, GRIS, VERT, ROUGE, "#6C5B9E", "#2A9D8F", "#B8860B"], "foreground": "#1C2430", "background": "#FFFFFF", "tableAccent": BLEU,
        "visualStyles": {"page": {"*": {"background": [{"color": {"solid": {"color": "#F1F4F8"}}, "transparency": 0}]}},
                         "*": {"*": {"background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                                     "border": [{"show": True, "color": {"solid": {"color": "#D9E0E9"}}, "radius": 8}],
                                     "title": [{"fontColor": {"solid": {"color": BLEU}}, "bold": True, "fontSize": 13}]}}}})
    d = RAPPORT / "definition"
    versions = {"visual": "2.16.0", "report": "3.5.0", "page": "2.4.0"}
    ecrire(d / "version.json", {"$schema": f"{SCHEMAS}/item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    ecrire(d / "report.json", {
        "$schema": f"{SCHEMAS}/item/report/definition/report/3.5.0/schema.json",
        "themeCollection": {"baseTheme": {"name": THEME, "reportVersionAtImport": versions, "type": "SharedResources"},
                            "customTheme": {"name": "Megawatts.json", "reportVersionAtImport": versions, "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "SharedResources", "type": "SharedResources", "items": [{"name": THEME, "path": f"BaseThemes/{THEME}.json", "type": "BaseTheme"}]},
                             {"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": "Megawatts.json", "path": "Megawatts.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized", "defaultDrillFilterOtherVisuals": True,
                     "allowChangeFilterTypes": True, "useEnhancedTooltips": True, "useDefaultAggregateDisplayName": True}})
    code = lambda *m: identifiant(*m).replace("-", "")[:20]
    for ancien in (d / "pages").glob("*/visuals/*/visual.json"):
        ancien.unlink()
        ancien.parent.rmdir()
    for p, (titre, contenu, separes) in PAGES.items():
        for i, (nom, x, y, w, h, v, *f) in enumerate(contenu()):
            ecrire(d / "pages" / code("page", p) / "visuals" / code("visuel", p, nom) / "visual.json", {
                "$schema": f"{SCHEMAS}/item/report/definition/visualContainer/2.16.0/schema.json", "name": code("visuel", p, nom),
                "position": {"x": x, "y": y, "z": (i + 1) * 1000, "height": h, "width": w, "tabOrder": (i + 1) * 1000}, "visual": v}
                | ({"filterConfig": {"filters": f[0]}} if f else {}))
        ecrire(d / "pages" / code("page", p) / "page.json", {
            "$schema": f"{SCHEMAS}/item/report/definition/page/2.2.0/schema.json", "name": code("page", p), "displayName": titre, "displayOption": "FitToPage", "height": 1080, "width": 1920}
            | ({"visualInteractions": [{"source": code("visuel", p, a), "target": code("visuel", p, b), "type": "NoFilter"} for a, b in separes]} if separes else {}))
    ecrire(d / "pages" / "pages.json", {"$schema": f"{SCHEMAS}/item/report/definition/pagesMetadata/1.1.0/schema.json",
                                        "pageOrder": [code("page", p) for p in PAGES], "activePageName": code("page", "demain")})


def main() -> None:
    ecrire_modele()
    ecrire_pages()
    print(f"{len(TABLES)} tables, {sum(len(t[2]) for t in TABLES.values())} mesures, {len(RELATIONS)} relations, {len(PAGES)} pages")


if __name__ == "__main__":
    main()
