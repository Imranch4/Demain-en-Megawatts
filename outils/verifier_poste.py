"""Vérifie que le PC Windows a tout ce qu'il faut pour le projet.

Usage : python outils/verifier_poste.py
"""
import shutil
import subprocess
import sys


def lancer(*commande: str) -> str:
    """Renvoie le texte affiché par la commande, ou "" si elle échoue."""
    try:
        r = subprocess.run(commande, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def main() -> int:
    memoire = lancer("docker", "info", "--format", "{{.MemTotal}}")
    power_bi = lancer(
        "powershell", "-NoProfile", "-Command",
        "(Get-AppxPackage Microsoft.MicrosoftPowerBIDesktop).Version",
    )
    controles = {
        "Python 3.13": (sys.version_info[:2] == (3, 13), sys.version.split()[0]),
        "Git": (bool(v := lancer("git", "--version")), v),
        "GitHub connecté": (bool(lancer("gh", "auth", "token")), ""),
        "Docker démarré": (memoire.isdigit(), f"{int(memoire) / 1e9:.1f} Go pour Docker" if memoire.isdigit() else ""),
        "Docker Compose": (bool(v := lancer("docker", "compose", "version", "--short")), v),
        "Power BI Desktop (Microsoft Store)": (bool(power_bi), power_bi),
        "Disque : 20 Go libres": ((libre := shutil.disk_usage(".").free / 1e9) >= 20, f"{libre:.0f} Go"),
    }
    for nom, (ok, detail) in controles.items():
        print(f"{'OK    ' if ok else 'MANQUE'}  {nom}  {detail}")
    return 0 if all(ok for ok, _ in controles.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
