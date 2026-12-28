"""Étape 11 : fabrique la vidéo de présentation (image, voix de synthèse et sous-titres).

    python outils/creer_video.py            # la vidéo complète
    python outils/creer_video.py --images   # seulement une image par phrase, pour relire

Tout tourne sur le PC, sans service payant. Voix : Piper, fr_FR-siwis-medium (données SIWIS, CC-BY 4.0),
à placer dans models/voix. Les chiffres sont recalculés depuis les fichiers de src/exporter_power_bi.py.
"""
import json
import subprocess
import sys
import wave
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import imageio_ffmpeg
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parent.parent
DONNEES = Path("C:/Users/Public/demain-en-megawatts")
VOIX = RACINE / "models" / "voix" / "fr_FR-siwis-medium.onnx"
SORTIE = RACINE / "docs" / "video" / "demain-en-megawatts.mp4"
TRAVAIL = RACINE / "data" / "interim" / "video"
L, H, IPS = 1920, 1080, 25
FOND, BLEU, ORANGE, GRIS, NOIR, BLANC = "#F1F4F9", "#1F4E79", "#E07B39", "#64748B", "#1E293B", "#FFFFFF"
NUIT, VERT = "#0F2A44", "#2E7D5B"

# (scène, texte affiché, texte lu s'il est différent)
PHRASES = [
    ("courbe", "Mardi 29 décembre 2026. Vers 9 heures, la France devrait consommer environ 61 000 mégawatts d'électricité.",
     "Mardi vingt-neuf décembre deux mille vingt-six. Vers neuf heures, la France devrait consommer environ soixante et un mille mégawatts d'électricité."),
    ("marge", "Un analyste énergie a besoin de ce chiffre la veille. Et il doit savoir s'il peut s'y fier.", None),
    ("titre", "Demain en Mégawatts répond à ces deux questions, avec des données publiques.", None),
    ("chaine", "Chaque jour à 12 h 15, Airflow télécharge les données. Databricks les nettoie et les contrôle. Puis le modèle prévoit les 24 heures du lendemain.",
     "Chaque jour à midi et quart, Ère flo télécharge les données. Data briks les nettoie et les contrôle. Puis le modèle prévoit les vingt-quatre heures du lendemain."),
    ("regle0", "Une règle stricte : n'utiliser que ce qui était connu la veille à midi.", None),
    ("regle1", "Même pour la météo : c'est celle prévue 48 heures avant, jamais la vraie.", "Même pour la météo : c'est celle prévue quarante-huit heures avant, jamais la vraie."),
    ("modele", "Le modèle part de la même heure, une semaine avant. Il corrige selon la température et le calendrier. Puis LightGBM affine le résultat.",
     "Le modèle part de la même heure, une semaine avant. Il corrige selon la température et le calendrier. Puis Laïte Gé Bé Aime affine le résultat."),
    ("test", "Pour le juger, une année entière a été mise de côté. Un seul résultat, gardé tel quel.", None),
    ("barres0", "Erreur moyenne : 1 098 mégawatts, soit 2,13 %. C'est 68,5 % de moins que la règle simple.",
     "Erreur moyenne : mille quatre-vingt-dix-huit mégawatts, soit deux virgule treize pour cent. C'est soixante-huit virgule cinq pour cent de moins que la règle simple."),
    ("barres1", "Mais la prévision de RTE, corrigée de son écart habituel, reste meilleure : 901 mégawatts.",
     "Mais la prévision de Erre Té Eu, corrigée de son écart habituel, reste meilleure : neuf cent un mégawatts."),
    ("qualite", "Le rapport Power BI le montre clairement, mois par mois.", "Le rapport Paoueur Bi Aïe le montre clairement, mois par mois."),
    ("fourchette", "Chaque prévision a une fourchette. Au test final, elle contenait la vraie valeur dans 83,6 % des cas.",
     "Chaque prévision a une fourchette. Au test final, elle contenait la vraie valeur dans quatre-vingt-trois virgule six pour cent des cas."),
    ("froid", "Quand faut-il se méfier ? Par grand froid. Sous 2 degrés, l'erreur double.", "Quand faut-il se méfier ? Par grand froid. Sous deux degrés, l'erreur double."),
    ("pire", "La pire journée : le 5 janvier 2026, un jour de rentrée et de grand froid. Le modèle avait prévu trop bas.",
     "La pire journée : le cinq janvier deux mille vingt-six, un jour de rentrée et de grand froid. Le modèle avait prévu trop bas."),
    ("verif", "Pour vérifier le rapport, quinze chiffres ont été recalculés en SQL. Les quinze sont identiques.",
     "Pour vérifier le rapport, quinze chiffres ont été recalculés en Esse Cu Elle. Les quinze sont identiques."),
    ("limites", "Les limites : peu d'hivers pour apprendre, une fourchette trop étroite par grand froid, et un ordinateur qui doit rester allumé.", None),
    ("fin", "Demain en Mégawatts : une prévision, sa marge d'erreur, et ses limites.", None),
]
ANIMEES = {"courbe", "marge", "chaine", "regle0", "modele", "test", "barres0"}
PAUSE = 0.35
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


@lru_cache(None)
def police(taille: int, gras: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(f"C:/Windows/Fonts/{'seguisb' if gras else 'segoeui'}.ttf", taille)


def doux(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def texte(d, xy, t, taille, couleur=NOIR, gras=False, ancre="la"):
    d.text(xy, t, font=police(taille, gras), fill=couleur, anchor=ancre)


def lignes(t: str, taille: int, largeur: int, gras=False) -> list[str]:
    sortie = [""]
    for mot in t.split(" "):
        essai = f"{sortie[-1]} {mot}".strip()
        if police(taille, gras).getlength(essai) > largeur and sortie[-1] and mot not in (":", "?", "!"):
            sortie.append(mot)
        else:
            sortie[-1] = essai
    return sortie


def paragraphe(d, xy, t, taille, largeur, couleur=NOIR, gras=False, ancre="la"):
    for i, l in enumerate(lignes(t, taille, largeur, gras)):
        texte(d, (xy[0], xy[1] + i * int(taille * 1.35)), l, taille, couleur, gras, ancre)


def carte(d, boite, fond=BLANC, bord="#DCE3EC", epais=2):
    d.rounded_rectangle(boite, 18, fill=fond, outline=bord, width=epais)


def charger() -> dict:
    e, j = pd.read_parquet(DONNEES / "erreurs.parquet"), pd.read_parquet(DONNEES / "journees.parquet")
    e, j = e[e.periode == "Test final"], j[j.periode == "Test final"]
    erreurs = e.groupby("methode").erreur.mean()
    m = e[e.methode == "Notre modèle"]
    demain = json.loads((RACINE / "docs" / "resultats" / "11_prevision_video.json").read_text(encoding="utf-8"))
    sql = json.loads((RACINE / "docs" / "resultats" / "10_powerbi.json").read_text(encoding="utf-8"))
    pire = j.loc[j.erreur.idxmax()]
    # La vidéo dit ces chiffres : si les données changent, on s'arrête ici.
    assert {k: round(v) for k, v in erreurs.items()} == {"Notre modèle": 1098, "Règle simple": 3489, "RTE brut": 1398, "RTE corrigé": 901}
    assert round(m.erreur_pct.mean() * 100, 2) == 2.13 and round((1 - erreurs["Notre modèle"] / erreurs["Règle simple"]) * 100, 1) == 68.5
    assert round(m.dans_fourchette.mean() * 100, 1) == 83.6 and len(m) == 8754
    assert round(m[m.temperature_classe == "Moins de 2 °C"].erreur.mean()) == 2331
    assert (str(pire.date)[:10], round(pire.erreur), pire.sens) == ("2026-01-05", 5176, "Trop bas")
    assert demain["jour"] == "2026-12-29" and max(demain["prevision"]) == demain["prevision"][9] == 61161
    assert json.dumps(sql).count('"identiques": true') == 15
    return {"demain": demain, "erreurs": erreurs}


def melange(a: str, b: str, r: float) -> str:
    c = [int(a[i:i + 2], 16) * (1 - r) + int(b[i:i + 2], 16) * r for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x):02X}" for x in c)


def courbe(d, p: dict, avance: float, marge: float):
    """Trace la prévision jusqu'à l'heure `avance` ; `marge` ouvre la fourchette, de 0 à 1."""
    texte(d, (110, 60), "Consommation d'électricité prévue en France", 50, BLEU, True)
    texte(d, (110, 128), "Mardi 29 décembre 2026, en mégawatts, heure par heure", 32, GRIS)
    carte(d, (90, 195, 1830, 890))
    X, Y = lambda h: 260 + h * 1500 / 23, lambda v: 800 - (v - 42000) * 540 / 24000
    if marge:
        haut = [(X(h), Y(v + (b - v) * marge)) for h, (v, b) in enumerate(zip(p["prevision"], p["haut"]))]
        bas = [(X(h), Y(v + (b - v) * marge)) for h, (v, b) in enumerate(zip(p["prevision"], p["bas"]))]
        d.polygon(haut + bas[::-1], fill="#D5E2F0")
    for v in range(45000, 70000, 5000):
        d.line((240, Y(v), 1780, Y(v)), fill="#E6EBF2", width=2)
        texte(d, (225, Y(v)), f"{v:,}".replace(",", " "), 26, GRIS, ancre="rm")
    for h in range(0, 24, 3):
        texte(d, (X(h), 840), f"{h} h", 26, GRIS, ancre="mm")
    n = min(int(avance), 23)
    trace = [(X(h), Y(v)) for h, v in enumerate(p["prevision"][:n + 1])]
    if n < 23:
        r = avance - n
        trace.append((X(avance), Y(p["prevision"][n] * (1 - r) + p["prevision"][n + 1] * r)))
    if len(trace) > 1:
        d.line(trace, fill=BLEU, width=9, joint="curve")
    if avance >= 9:
        x, y = X(9), Y(p["prevision"][9])
        d.ellipse((x - 14, y - 14, x + 14, y + 14), fill=ORANGE)
        if not marge:
            texte(d, (x, y - 28), "61 161 MW à 9 h", 44, ORANGE, True, "ms")
    if marge > 0.9:
        texte(d, (X(14.5), 735), "± 2 766 MW : la marge à prévoir", 44, ORANGE, True, "mm")


def cartes(d, r: float, blocs: list, y: int = 370, pas: float = 0.17, haut: int = 300):
    """Des cartes qui arrivent l'une après l'autre, reliées par des flèches."""
    n = len(blocs)
    ecart = 1780 / n
    for i, (titre, detail, coul) in enumerate(blocs):
        a = doux((r - i * pas) / 0.12)
        if a:
            x, yy, large = 70 + ecart * i + 22, y + (1 - a) * 40, ecart - 44
            carte(d, (x, yy, x + large, yy + haut))
            d.rounded_rectangle((x, yy, x + large, yy + 82), 18, fill=coul)
            texte(d, (x + large / 2, yy + 41), titre, 34, BLANC, True, "mm")
            paragraphe(d, (x + large / 2, yy + 115), detail, 32, large - 40, ancre="ma")
            if i:
                d.polygon([(x - 34, yy + 130), (x - 10, yy + 150), (x - 34, yy + 170)], fill=ORANGE)


@lru_cache(None)
def capture(nom: str) -> Image.Image:
    im = Image.open(RACINE / "docs" / "images" / f"{nom}.png").convert("RGB")
    return im.resize((1340, round(1340 * im.height / im.width)), Image.LANCZOS)


def ecran(im, d, titre, nom, zone, force, grand, dessous, couleur=BLEU):
    """Une page du rapport à gauche, un cadre orange sur la zone utile, le chiffre clé à droite."""
    texte(d, (60, 42), titre, 46, BLEU, True)
    c, k = capture(nom), 1340 / 1166
    x0, y0 = 60, 130
    im.paste(c, (x0, y0))
    d.rectangle((x0 - 2, y0 - 2, x0 + c.width + 1, y0 + c.height + 1), outline="#C9D3E0", width=2)
    if force > 0:
        z = [x0 + zone[0] * k, y0 + zone[1] * k, x0 + zone[2] * k, y0 + zone[3] * k]
        e = 14 * (1 - force)
        d.rounded_rectangle((z[0] - e, z[1] - e, z[2] + e, z[3] + e), 10, outline=ORANGE, width=6)
        carte(d, (1430, 260, 1870, 740))
        texte(d, (1650, 390), grand, 92 if len(grand) < 8 else 72, couleur, True, "mm")
        paragraphe(d, (1650, 480), dessous, 34, 390, NOIR, ancre="ma")


def scene(nom: str, r: float, t: float, donnees: dict) -> Image.Image:
    """r : avancement de la phrase, de 0 à 1. t : secondes depuis son début."""
    im = Image.new("RGB", (L, H), FOND)
    d = ImageDraw.Draw(im)
    f = doux((t - 0.5) / 0.5)
    if nom == "courbe":
        courbe(d, donnees["demain"], 23 * doux(r / 0.8), 0)
    elif nom == "marge":
        courbe(d, donnees["demain"], 23, doux((r - 0.45) / 0.25))
    elif nom == "titre":
        im.paste(NUIT, (0, 0, L, H))
        texte(d, (960, 230), "Demain en Mégawatts", 110, BLANC, True, "mm")
        texte(d, (960, 340), "la consommation électrique française, prévue la veille", 44, "#B8CCE0", ancre="mm")
        for x, q in ((490, "Combien d'électricité demain ?"), (1430, "Peut-on se fier à la prévision ?")):
            carte(d, (x - 420, 500, x + 420, 700), "#1B3D5F", ORANGE, 4)
            texte(d, (x, 600), q, 46, BLANC, True, "mm")
    elif nom == "chaine":
        texte(d, (110, 70), "Chaque jour, dans l'ordre", 50, BLEU, True)
        texte(d, (110, 138), "Si un contrôle échoue, la chaîne s'arrête : aucune prévision plutôt qu'une prévision fausse.", 32, GRIS)
        cartes(d, r, [("Sources", "RTE, Open-Meteo, data.gouv.fr", GRIS), ("Airflow", "télécharge à 12 h 15", "#A8683A"), ("Databricks", "nettoie et passe 12 contrôles", "#7B8794"),
                      ("Modèle", "prévoit les 24 heures de demain", VERT), ("Power BI", "3 pages pour décider", BLEU)])
    elif nom.startswith("regle"):
        texte(d, (110, 70), "Ne pas tricher avec le futur", 50, BLEU, True)
        texte(d, (110, 138), "Pour prévoir demain, il est aujourd'hui midi.", 32, GRIS)
        a = 1 if nom == "regle1" else doux(r / 0.3)
        b = 1 if nom == "regle1" else doux((r - 0.5) / 0.3)
        for x, coul, titre, points, force in ((90, VERT, "Autorisé", ["Consommation jusqu'à 11 h", "Météo prévue 48 h avant", "Jours fériés et vacances"], a),
                                              (980, ORANGE, "Interdit", ["Consommation après 11 h", "Vraie météo de demain", "Prévision de RTE dans le modèle"], b)):
            if force:
                carte(d, (x, 240, x + 850, 830), BLANC, coul, 5)
                texte(d, (x + 425, 320), titre, 56, coul, True, "mm")
                for i, p in enumerate(points):
                    fort = nom == "regle1" and i == 1 and f > 0
                    y = 440 + i * 125
                    if fort:
                        d.rounded_rectangle((x + 40, y - 48, x + 810, y + 48), 14, fill="#FFF1E6" if coul == ORANGE else "#E6F3EC")
                    texte(d, (x + 425, y), p, 42, coul if fort else NOIR, fort, "mm")
    elif nom == "modele":
        texte(d, (110, 70), "Comment le modèle calcule", 50, BLEU, True)
        texte(d, (110, 138), "Il réapprend chaque mois, avec le passé seulement.", 32, GRIS)
        cartes(d, r, [("1. Départ", "La même heure, une semaine avant", GRIS), ("2. Droites", "Corrigent selon le froid, la chaleur, les fériés et les vacances", BLEU),
                      ("3. LightGBM", "Corrige ce qui reste avec des arbres de décision", VERT)], pas=0.32, haut=320)
    elif nom == "test":
        texte(d, (110, 70), "Une année mise de côté", 50, BLEU, True)
        texte(d, (110, 138), "Les données sont séparées par dates, jamais au hasard.", 32, GRIS)
        # largeurs proportionnelles aux mois : 9, 12 et 12
        x0 = 130
        for mois, titre, dates, coul, seuil in ((9.3, "Premier apprentissage", "janv. à oct. 2024", GRIS, 0), (12, "Réglage", "nov. 2024 à oct. 2025", BLEU, 0.2), (12, "Test final", "nov. 2025 à oct. 2026", ORANGE, 0.45)):
            large = mois * 1660 / 33.3
            if r >= seuil:
                a = doux((r - seuil) / 0.15)
                d.rectangle((x0, 420, x0 + max(large * a - 8, 0), 560), fill=coul)
                if a > 0.9:
                    texte(d, (x0 + large / 2, 490), titre, 40, BLANC, True, "mm")
                    texte(d, (x0 + large / 2, 605), dates, 34, NOIR, ancre="mm")
            x0 += large
        if r > 0.7:
            texte(d, (960, 740), "8 754 heures jamais utilisées pour choisir le modèle", 46, ORANGE, True, "mm")
    elif nom.startswith("barres"):
        fin = nom == "barres1"
        texte(d, (110, 60), "Erreur moyenne au test final", 50, BLEU, True)
        texte(d, (110, 128), "En mégawatts, de novembre 2025 à octobre 2026. Plus court = mieux.", 32, GRIS)
        carte(d, (90, 195, 1830, 890))
        a = 1 if fin else doux(r / 0.4)
        ordre = [("Règle simple", "#94A3B8"), ("RTE brut", "#94A3B8"), ("Notre modèle", BLEU), ("RTE corrigé", ORANGE)]
        for i, (m, coul) in enumerate(ordre):
            y, v = 270 + i * 150, donnees["erreurs"][m]
            voile = m.startswith("RTE") and not fin
            c = melange(coul, BLANC, 0.65 * (1 if voile else 1 - f if m.startswith("RTE") else 0))
            texte(d, (430, y + 45), m, 40, GRIS if voile else NOIR, not voile, "rm")
            d.rectangle((460, y, 460 + v * a * 0.33, y + 90), fill=c)
            if a > 0.95 and not voile:
                texte(d, (480 + v * 0.33, y + 45), f"{v:,.0f}".replace(",", " "), 50, coul if m != "Règle simple" else GRIS, True, "lm")
        if not fin and r > 0.6:
            texte(d, (1450, 615), "- 68,5 %", 84, BLEU, True, "mm")
            texte(d, (1450, 685), "face à la règle simple", 32, GRIS, ancre="mm")
        if fin and f > 0:
            texte(d, (1370, 745), "RTE corrigé reste meilleur", 46, ORANGE, True, "mm")
            texte(d, (1370, 800), "notre erreur est 22 % plus élevée", 32, GRIS, ancre="mm")
    elif nom == "qualite":
        ecran(im, d, "Qualité des prévisions", "qualite_previsions", (15, 138, 768, 393), f, "+ 22 %", "d'erreur par rapport à RTE corrigé, affiché en haut de la page", ORANGE)
    elif nom == "fourchette":
        ecran(im, d, "La fourchette est-elle honnête ?", "qualite_previsions", (15, 402, 579, 602), f, "83,6 %", "des heures dans la fourchette. Objectif : 80 %")
    elif nom == "froid":
        ecran(im, d, "Quand faut-il se méfier ?", "analyse_erreurs", (15, 138, 391, 350), f, "2 331 MW", "d'erreur sous 2 °C, contre 1 098 MW en moyenne", ORANGE)
    elif nom == "pire":
        ecran(im, d, "Les dix pires journées", "analyse_erreurs", (15, 360, 767, 603), f, "5 176 MW", "d'erreur moyenne le 5 janvier 2026, à -1,8 °C", ORANGE)
    elif nom == "verif":
        texte(d, (110, 70), "Le rapport est vérifié", 50, BLEU, True)
        for x, titre, detail in ((90, "Power BI", "15 chiffres lus dans le rapport"), (980, "SQL", "15 chiffres recalculés dans Databricks")):
            carte(d, (x, 240, x + 850, 520))
            texte(d, (x + 425, 340), titre, 70, BLEU, True, "mm")
            texte(d, (x + 425, 435), detail, 36, GRIS, ancre="mm")
        if f > 0:
            texte(d, (960, 690), "15 sur 15 identiques", 96, VERT, True, "mm")
    elif nom == "limites":
        texte(d, (110, 70), "Ce qu'il faut savoir", 50, BLEU, True)
        for i, (titre, detail) in enumerate((("Peu d'hivers pour apprendre", "Les données utilisables commencent en janvier 2024."),
                                             ("Fourchette trop étroite par grand froid", "66 % des heures dedans sous 2 °C, au lieu de 80 %."),
                                             ("Un PC qui doit rester allumé", "Airflow tourne sur un ordinateur, pas sur un serveur."))):
            y = 200 + i * 225
            carte(d, (110, y, 1810, y + 190))
            d.rounded_rectangle((110, y, 128, y + 190), 8, fill=ORANGE)
            texte(d, (180, y + 65), titre, 46, NOIR, True, "lm")
            texte(d, (180, y + 130), detail, 36, GRIS, ancre="lm")
    else:
        im.paste(NUIT, (0, 0, L, H))
        texte(d, (960, 230), "Demain en Mégawatts", 110, BLANC, True, "mm")
        texte(d, (960, 340), "une prévision, sa marge d'erreur, et ses limites", 46, "#B8CCE0", ancre="mm")
        texte(d, (960, 490), "Airflow  ·  Databricks  ·  PySpark  ·  LightGBM  ·  MLflow  ·  Power BI", 42, ORANGE, True, "mm")
        for i, l in enumerate(["Projet personnel, sans lien officiel avec RTE, Open-Meteo ou data.gouv.fr.",
                               "Sources : RTE éCO2mix via ODRÉ et data.gouv.fr (Licence Ouverte 2.0) ; Weather data by Open-Meteo.com (CC BY 4.0).",
                               "Voix de synthèse : Piper, voix SIWIS (CC-BY 4.0)."]):
            texte(d, (960, 630 + i * 55), l, 32, "#B8CCE0", ancre="mm")
    return im


def sous_titre(im: Image.Image, t: str) -> None:
    d = ImageDraw.Draw(im)
    ls = lignes(t, 38, 1560, True)
    haut = 1056 - len(ls) * 52 - 20
    large = max(police(38, True).getlength(l) for l in ls) / 2 + 34
    d.rounded_rectangle((960 - large, haut, 960 + large, 1056), 14, fill="#0B1B2B")
    for i, l in enumerate(ls):
        texte(d, (960, haut + 36 + i * 52), l, 38, BLANC, True, "mm")


def parler() -> list[float]:
    """Une piste son complète, et la durée de chaque phrase."""
    from piper_tts import PiperVoice, SynthesisConfig
    voix = PiperVoice.load(str(VOIX))
    morceaux, durees = [], []
    for _, affiche, lu in PHRASES:
        parts = list(voix.synthesize(lu or affiche, SynthesisConfig(length_scale=1.0)))
        taux = parts[0].sample_rate
        son = np.concatenate([x for p in parts for x in (p.audio_int16_array, np.zeros(int(0.18 * taux), np.int16))])
        n = int(np.ceil((len(son) / taux + PAUSE) * IPS))          # nombre entier d'images : le son reste calé
        morceaux.append(np.pad(son, (0, n * taux // IPS - len(son))))
        durees.append(n / IPS)
    with wave.open(str(TRAVAIL / "voix.wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(taux)
        w.writeframes(np.concatenate(morceaux).tobytes())
    return durees


def filmer(i: int, duree: float) -> Path:
    """Fabrique la vidéo muette d'une phrase."""
    (nom, t, _), donnees, fichier = PHRASES[i], charger(), TRAVAIL / f"scene{i:02}.mp4"
    ff = subprocess.Popen([FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{L}x{H}", "-r", str(IPS), "-i", "-",
                           "-c:v", "libx264", "-threads", "2", "-preset", "veryfast", "-tune", "stillimage", "-crf", "23", "-pix_fmt", "yuv420p", str(fichier)],
                          stdin=subprocess.PIPE)
    octets = b""
    for k in range(round(duree * IPS)):
        if nom in ANIMEES or k <= 26:
            im = scene(nom, min(k / IPS / (duree - PAUSE), 1), k / IPS, donnees)
            sous_titre(im, t)
            octets = im.tobytes()
        ff.stdin.write(octets)
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg a échoué")
    return fichier


def main() -> None:
    TRAVAIL.mkdir(parents=True, exist_ok=True)
    donnees = charger()
    if "--images" in sys.argv:
        for i, (nom, t, _) in enumerate(PHRASES):
            im = scene(nom, 1, 9, donnees)
            sous_titre(im, t)
            im.resize((960, 540), Image.LANCZOS).save(TRAVAIL / f"{i:02}_{nom}.png")
        return
    durees = parler()
    print("durée :", round(sum(durees), 1), "s", durees)
    if "--voix" in sys.argv:
        return
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(3) as groupe:                       # trois scènes à la fois
        morceaux = list(groupe.map(filmer, range(len(PHRASES)), durees))
    liste = TRAVAIL / "liste.txt"
    liste.write_text("".join(f"file '{m.name}'\n" for m in morceaux), encoding="utf-8")
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-i", str(liste), "-i", str(TRAVAIL / "voix.wav"), "-c:v", "copy",
                    "-af", "loudnorm=I=-16:TP=-1.5", "-ar", "44100", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(SORTIE)], check=True)
    print(SORTIE.name, round(SORTIE.stat().st_size / 1e6, 1), "Mo")


if __name__ == "__main__":
    main()
