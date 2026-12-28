# Étape 11 : la vidéo

[demain-en-megawatts.mp4](video/demain-en-megawatts.mp4) : 1 minute 54, sous-titrée, lisible sans le son.

Elle suit cinq idées : le besoin, la chaîne quotidienne, la règle « rien ne vient du futur », le résultat face à RTE, et les limites.

- Elle est fabriquée par [creer_video.py](../outils/creer_video.py), sur le PC, sans service payant.
- Les principaux chiffres dits à l'oral sont recalculés depuis les données. Si l'un d'eux ne correspond plus, le programme s'arrête.
- La prévision montrée est celle du 29 décembre 2026, gardée dans [ce fichier](resultats/11_prevision_video.json), car les données de Power BI changent chaque jour.
- La voix est une voix de synthèse (Piper, voix SIWIS, CC-BY 4.0), et la vidéo le dit.

Pour la refaire, placer le fichier de la voix `fr_FR-siwis-medium` dans `models/voix`, puis :

```powershell
.venv\Scripts\python -m pip install -r requirements-video.txt
.venv\Scripts\python outils\creer_video.py
```
