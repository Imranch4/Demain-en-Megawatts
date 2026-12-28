"""15 chiffres du rapport Power BI, comparés au SQL lancé dans Databricks. Cible : 15 sur 15.

    python outils/verifier_powerbi.py       (Power BI Desktop ouvert et actualisé)
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RACINE / "src"), str(RACINE / "outils")]

from client_powerbi import PowerBI  # noqa: E402
from connexion import client, sql  # noqa: E402

BILAN = RACINE / "docs" / "resultats" / "10_powerbi.json"
G, S = "workspace.megawatts_gold", "workspace.megawatts_silver"
# Le réel est repris dans Silver, pas dans Gold : une erreur de Gold se verrait aussi.
REEL = f"(SELECT heure_utc, max_by(consommation_mw, nature = 'definitif') AS reel FROM {S}.consommation_heure WHERE nature IN ('definitif', 'consolide') AND consommation_mw IS NOT NULL GROUP BY 1)"
TEST = f"""FROM {G}.prevision_test p JOIN {G}.test_final_donnees d USING (heure_utc) JOIN {REEL} r USING (heure_utc) JOIN {S}.calendrier_jour c ON c.jour = d.date_cible"""
REGLAGE = f"FROM {G}.prevision_reglage p JOIN {G}.test_final_donnees d USING (heure_utc) JOIN {REEL} r USING (heure_utc)"
DEMAIN = f"FROM {G}.prevision p WHERE p.date_cible = (SELECT max(date_cible) FROM {G}.prevision)"
MODELE, RTE = "abs(p.prevision_mw - r.reel)", "abs(p.rte_corrige_mw - r.reel)"


def filtre(mesure: str, *filtres: str, periode: str = "Test final") -> str:
    """Filtre comme le font les listes et les graphiques de la page."""
    return f"CALCULATE({', '.join([mesure, f"'Périodes'[periode] = \"{periode}\"", *filtres])})"


# (page, ce qu'on lit, DAX, SQL)
CHIFFRES = [
    ("Demain", "Pic prévu", "[Pic prévu]", f"SELECT max(p.prevision_mw) {DEMAIN}"),
    ("Demain", "Creux prévu", "[Creux prévu]", f"SELECT min(p.prevision_mw) {DEMAIN}"),
    ("Demain", "Marge à prévoir", "[Marge à prévoir]", f"SELECT avg(p.haut_mw - p.bas_mw) / 2 {DEMAIN}"),
    ("Demain", "Prévision à 19 h", "CALCULATE([Prévision], Demain[heure] = \"19h\")", f"SELECT avg(p.prevision_mw) {DEMAIN} AND p.heure = 19"),
    ("Qualité", "Erreur du modèle", filtre("[Erreur du modèle]"), f"SELECT avg({MODELE}) {TEST}"),
    ("Qualité", "Erreur du modèle en %", filtre("[Erreur du modèle en %]"), f"SELECT avg({MODELE} / r.reel) {TEST}"),
    ("Qualité", "Baisse face à la règle simple", filtre("[Baisse face à la règle simple]"), f"SELECT 1 - avg({MODELE}) / avg(abs(d.regle_simple_mw - r.reel)) {TEST}"),
    ("Qualité", "Écart face à RTE corrigé", filtre("[Écart face à RTE corrigé]"), f"SELECT avg({MODELE}) / avg({RTE}) - 1 {TEST}"),
    ("Qualité", "Part dans la fourchette, avril 2026", filtre("[Part dans la fourchette]", "Jours[mois] = \"2026-04\""),
     f"SELECT avg(int(r.reel BETWEEN p.bas_mw AND p.haut_mw)) {TEST} WHERE date_format(d.date_cible, 'yyyy-MM') = '2026-04'"),
    ("Qualité", "RTE brut, barre du graphique", filtre("[Erreur moyenne]", "'Méthodes'[methode] = \"RTE brut\""), f"SELECT avg(abs(d.prevision_rte_mw - r.reel)) {TEST}"),
    ("Qualité", "Erreur du modèle, période de réglage", filtre("[Erreur du modèle]", periode="Réglage"), f"SELECT avg({MODELE}) {REGLAGE}"),
    ("Erreurs", "Moins de 2 °C", filtre("[Erreur du modèle]", "Erreurs[temperature_classe] = \"Moins de 2 °C\""), f"SELECT avg({MODELE}) {TEST} WHERE d.temperature <= 2"),
    ("Erreurs", "RTE corrigé, jours fériés", filtre("[Erreur de RTE corrigé]", "Jours[type_jour] = \"Férié\""), f"SELECT avg({RTE}) {TEST} WHERE c.ferie"),
    ("Erreurs", "Erreur à 19 h", filtre("[Erreur du modèle]", "Heures[libelle] = \"19h\""), f"SELECT avg({MODELE}) {TEST} WHERE d.heure = 19"),
    ("Erreurs", "Pire journée", filtre("[Pire journée]"), f"SELECT max(e) FROM (SELECT avg({MODELE}) AS e {TEST} GROUP BY d.date_cible)"),
]


def main() -> None:
    pbi = PowerBI()
    try:
        ports = re.findall(r'"port"\s*:\s*(\d+)[^{]*?"parentWindowTitle"\s*:\s*"Demain en Megawatts', pbi.outil("connection_operations", operation="ListLocalInstances"))
        if not ports:
            raise SystemExit("Ouvre d'abord powerbi/Demain en Megawatts.pbip dans Power BI Desktop.")
        pbi.outil("connection_operations", operation="Connect", dataSource=f"localhost:{ports[0]}")
        lignes = ", ".join(f'ROW("n", {n}, "v", {dax})' for n, (_, _, dax, _) in enumerate(CHIFFRES))
        brut = pbi.outil("dax_query_operations", operation="Execute", query=f"EVALUATE UNION({lignes})")
    finally:
        pbi.fermer()
    lu = {int(n): float(v) for n, v in re.findall(r"^(\d+),(-?[\d.]+(?:E[-+]?\d+)?)\s*$", brut, re.M | re.I)}  # réponse en CSV
    if not lu:
        raise SystemExit("Réponse de Power BI non comprise :\n" + brut[:1500])
    w = client()
    w.current_user.me()
    with ThreadPoolExecutor(4) as equipe:
        attendus = [float(r[0][0]) for r in equipe.map(lambda c: sql(w, c[3]), CHIFFRES)]
    bilan = [{"page": page, "chiffre": nom, "sql": a, "power_bi": lu.get(n), "identiques": n in lu and abs(a - lu[n]) <= 1e-6 * max(1.0, abs(a))}
             for n, ((page, nom, _, _), a) in enumerate(zip(CHIFFRES, attendus))]
    for b in bilan:
        print("OK   " if b["identiques"] else "ÉCART", b)
    ok = sum(b["identiques"] for b in bilan)
    BILAN.write_text(json.dumps({"identiques": ok, "total": len(bilan), "chiffres": bilan}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{ok} chiffres identiques sur {len(bilan)}")


if __name__ == "__main__":
    main()
