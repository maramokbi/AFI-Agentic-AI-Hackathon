#!/usr/bin/env bash
# Démarre Rafik en local : PostgreSQL (si installé dans l'environnement micromamba), Ollama, puis l'API + l'interface.
#   ./lancer.sh            → http://127.0.0.1:8010
# Variables utiles : RAFIK_ENV (dossier micromamba, défaut ~/envs/rafik), RAFIK_PGDATA (défaut ~/data/rafik-pg),
# OLLAMA_BIN (défaut : ollama du PATH ou ~/.local/ollama/bin/ollama), RAFIK_DATE_REFERENCE (démonstration).
set -euo pipefail
ICI="$(cd "$(dirname "$0")" && pwd)"
ENVR="${RAFIK_ENV:-$HOME/envs/rafik}"
[ -d "$ENVR/bin" ] && export PATH="$ENVR/bin:$PATH"
PGDATA="${RAFIK_PGDATA:-$HOME/data/rafik-pg}"

if [ -d "$PGDATA" ] && command -v pg_ctl >/dev/null; then
  pg_ctl -D "$PGDATA" status >/dev/null 2>&1 || pg_ctl -D "$PGDATA" -l "$PGDATA/../rafik-pg.log" -w start
fi

OLLAMA_BIN="${OLLAMA_BIN:-$(command -v ollama || echo "$HOME/.local/ollama/bin/ollama")}"
if ! curl -s -m 2 http://127.0.0.1:11434/api/tags >/dev/null; then
  echo "Démarrage d'Ollama…"
  nohup env OLLAMA_HOST=127.0.0.1:11434 OLLAMA_KEEP_ALIVE=30m "$OLLAMA_BIN" serve >"$ICI/ollama.log" 2>&1 &
  for _ in $(seq 1 30); do curl -s -m 1 http://127.0.0.1:11434/api/tags >/dev/null && break; sleep 1; done
fi

if [ ! -d "$ICI/frontend/dist" ]; then (cd "$ICI/frontend" && npm install && npm run build); fi
cd "$ICI/backend"
echo "Rafik : http://127.0.0.1:8010"
exec python -m uvicorn rafik.api:app --host 127.0.0.1 --port 8010
