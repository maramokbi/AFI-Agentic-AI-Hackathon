# Dalila — Agent IA de l'AFI (Hackathon Agentic)

Agent qui guide les investisseurs vers les zones, les lots et les services de l'AFI,
en 8 langues. Les formats partagés par l'équipe sont dans [contracts.md](contracts.md),
les réglages dans [config.yaml](config.yaml).

## Démarrage (Windows, PowerShell)

```powershell
# 1. Environnement Python 3.11
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Modèle local
ollama pull qwen2.5:7b

# 3. API de l'agent
uvicorn agent.api:app --reload --port 8000

# 4. Tests
pytest
```

Vérification : ouvrir <http://localhost:8000/health>.

## Données et secrets

- `afi.sql`, les PDF de l'AFI et les dossiers `donnees/csv`, `donnees/ocr`, `donnees/index`
  restent sur chaque poste : ils ne vont jamais dans Git.
- Les mots de passe vont dans un fichier `.env` à la racine (exclu par `.gitignore`) :

  ```
  DB_USER=...
  DB_PASSWORD=...
  ```

## Dossiers

`langue/` · `donnees/` · `agent/` · `produit/` · `apprentissage/` · `tests/` · `mesures/`
