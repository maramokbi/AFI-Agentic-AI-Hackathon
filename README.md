# Dalila — Agent IA de l'AFI (Hackathon Agentic)

Le plan de travail de l'équipe est le document
**« Plan de tâches — ce soir et jusqu'à la démo »** : chaque personne y suit sa fiche
(P1 Langue, P2 Données, P3 Agent, P4 Produit).

Les formats partagés sont dans [contracts.md](contracts.md), les réglages dans
[config.yaml](config.yaml).

## Démarrage (Windows, PowerShell)

```powershell
git clone <url-du-depot> dalila
cd dalila
git checkout -b p1-langue   # ou p2-donnees, p3-agent, p4-produit
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Lancer l'API, puis la tester sur <http://localhost:8000/docs> :

```powershell
uvicorn agent.api:app --reload --port 8000
```

Lancer les tests :

```powershell
python -m pytest
```

## Données et secrets

- `afi.sql`, les PDF et les dossiers `donnees/csv`, `donnees/ocr`, `donnees/index` ne vont
  jamais dans Git. Les CSV sont partagés par P2 sur le Drive du groupe : les décompresser
  dans `donnees/csv/`.
- Aucune clé, aucun mot de passe, aucune donnée personnelle dans Git. Les mots de passe
  vont dans un fichier `.env` (exclu par `.gitignore`).
