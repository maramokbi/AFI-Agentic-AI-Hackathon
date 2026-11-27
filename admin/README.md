# Admin des données de Dalila

Interface pour corriger les données sans toucher au code : zones, lots, FAQ, pages web, codes,
et les PDF avec leur OCR.

```powershell
docker compose up -d
.venv\Scripts\Activate.ps1
uvicorn admin.app:app --port 8001
```

Ouvrir <http://localhost:8001/admin> (identifiants `ADMIN_USER` / `ADMIN_PASSWORD` du fichier `.env`).

| Écran | Ce qu'on y fait |
|---|---|
| **Pilotage** | chiffres clés, alertes (pages à vérifier, codes sans sens), actions : reconstruire depuis afi.sql, inventaire des PDF, mettre à jour l'index, contrôles ; suivi des tâches |
| **Tester la recherche** | poser une question comme l'agent et voir les passages trouvés |
| **PDF & OCR** | ajouter / remplacer un PDF, lancer l'OCR, voir l'avancement et la confiance par document |
| Document → page | l'image de la page à gauche, le texte à droite : corriger, valider, revenir au texte OCR, refaire l'OCR de la page |
| Zones, Lots, Commodités, Services, FAQ, Pages web, Règles | lister, chercher, modifier, supprimer, exporter en CSV |
| Codes | donner un sens aux codes `LOT_ETAT`… et cocher « disponible » |
| Index (passages) | voir ce que la recherche indexe ; corriger une traduction |
| Journal | chaque modification avec l'avant / après |

Règles :

- Une ligne modifiée ici est **verrouillée** : « Reconstruire depuis afi.sql » ne l'écrase plus.
- Après chaque modification, l'index se met à jour en arrière-plan (voir Pilotage → Tâches).
- Supprimer un PDF le déplace dans `donnees/pdf/_corbeille` (récupérable).
- L'OCR depuis l'admin nécessite PaddleOCR sur ce poste ; sinon il se fait sur le PC GPU (voir `donnees/README.md`).
