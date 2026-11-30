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

## Lancer Dalila (démo, port 8020)

La démo complète est sur la branche **`dalila-intelligence`** et s'ouvre sur
<http://127.0.0.1:8020/#assistant>. `produit/site_local/serveur.py` relie la page, l'agent,
la dictée et la lecture vocale. Il ne démarre pas les autres services.

Préparer la branche, dans l'environnement activé :

```powershell
git checkout dalila-intelligence
pip install -r requirements.txt -r requirements-p4-stt.txt
```

Avant de lancer : créer `.env` à partir de `.env.example`, remplir la base
(voir [donnees/README.md](donnees/README.md)) et démarrer Ollama avec `qwen2.5:7b`.

Lancer la base, puis chaque serveur dans son propre terminal, depuis la racine du dépôt
et avec l'environnement activé :

```powershell
docker compose up -d

# Terminal 1 : page et agent
python -m uvicorn produit.site_local.serveur:app --host 127.0.0.1 --port 8020

# Terminal 2 : admin des données
python -m uvicorn admin.app:app --host 127.0.0.1 --port 8001

# Terminal 3 : dictée (Whisper)
python -m uvicorn produit.api:app --host 127.0.0.1 --port 8002
```

| Service | Adresse |
|---|---|
| **Dalila : page et agent** | <http://127.0.0.1:8020/#assistant> |
| Documentation de l'API | <http://127.0.0.1:8020/docs> |
| Admin des données | <http://127.0.0.1:8001/admin> |
| Dictée (Whisper) | <http://127.0.0.1:8002/health> |
| PostgreSQL + pgvector | port 5432 |
| Ollama | port 11434 |

La lecture vocale (edge-tts) a besoin d'Internet et envoie le texte des réponses à Microsoft.
Le moteur Pocket TTS (port 8003) est facultatif : la démo ne l'utilise pas
(voir [produit/README.md](produit/README.md)).

## Tests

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
