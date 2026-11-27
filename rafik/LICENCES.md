# Modèles, services et bibliothèques utilisés — licences et coûts

Tout s'exécute en local : **coût d'usage 0 DT**, aucun appel à un service externe payant, aucune donnée de marché
transmise hors du poste (exigence de confidentialité, section XI du cahier des charges).

| Composant | Rôle | Licence | Coût |
|---|---|---|---|
| Qwen2.5-7B-Instruct (via Ollama, quantifié 4 bits) | Compréhension, choix des outils, rédaction FR / AR / tunisien | Apache-2.0 | 0 (GPU local, ~5 Go de mémoire) |
| BAAI bge-m3 (via Ollama) | Vecteurs multilingues pour la recherche (1024 dimensions) | MIT | 0 |
| Ollama 0.40 | Serveur de modèles local | MIT | 0 |
| PostgreSQL 17 | Base de données, plein texte arabe et français | PostgreSQL License | 0 |
| pgvector 0.8 | Recherche par similarité (index HNSW) | PostgreSQL License | 0 |
| FastAPI, Uvicorn, SQLAlchemy, Pydantic | API | MIT | 0 |
| psycopg 3 | Pilote PostgreSQL | LGPL-3.0 | 0 |
| openpyxl, httpx, BeautifulSoup | Import Excel, lecture des sources publiques | MIT | 0 |
| React, React Router, Vite, Tailwind CSS, lucide-react | Interface | MIT / ISC | 0 |
| IBM Plex Sans + Plex Sans Arabic, Source Serif 4, Noto Naskh Arabic | Polices (embarquées) | SIL Open Font License 1.1 | 0 |

Matériel de démonstration : processeur i7-12800H, 32 Go de RAM, GPU NVIDIA RTX A2000 8 Go. Le serveur de l'AFI
(8 vCPU, 16 Go, sans GPU) peut faire tourner Rafik ; sans GPU, la rédaction par le modèle 7B est plus lente
(compter plusieurs dizaines de secondes par réponse) : un modèle plus petit ou un GPU est à prévoir en production.
