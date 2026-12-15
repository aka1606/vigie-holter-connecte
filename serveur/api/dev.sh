#!/usr/bin/env bash
# Lance Vigie en local sur http://127.0.0.1:8000 (SQLite, sans Docker). VIGIE_HOST=0.0.0.0 pour l'ouvrir au réseau local.
set -euo pipefail
cd "$(dirname "$0")"

PY=python3
[ -x /opt/homebrew/bin/python3 ] && PY=/opt/homebrew/bin/python3
if [ ! -d .venv-local ]; then
  "$PY" -m venv .venv-local
  .venv-local/bin/pip install -q -r requirements-dev.txt
fi

if [ ! -f .env.dev ]; then
  # Secrets générés une fois pour ce poste ; .env.dev n'est jamais versionné.
  cat > .env.dev <<ENV
VIGIE_DEV=1
VIGIE_COOKIE_SECURE=0
VIGIE_DATABASE_URL=sqlite:///./vigie-dev.db
VIGIE_DATA_KEY=$(.venv-local/bin/python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')
VIGIE_INGEST_TOKEN=$(.venv-local/bin/python -c 'import secrets; print(secrets.token_urlsafe(32))')
VIGIE_SMTP_HOST=127.0.0.1
VIGIE_SMTP_PORT=1025
VIGIE_PUBLIC_URL=http://127.0.0.1:8000
ENV
fi
set -a; source .env.dev; set +a

.venv-local/bin/python -m app.seed
# VIGIE_HOST=0.0.0.0 ./dev.sh : écoute aussi sur le réseau local, pour que le Node-RED de la Raspberry joigne l'API.
HOST="${VIGIE_HOST:-127.0.0.1}"
echo
echo "Documentation interactive : http://127.0.0.1:8000/docs"
[ "$HOST" != "127.0.0.1" ] && echo "API joignable sur le réseau : http://$(ipconfig getifaddr en0 2>/dev/null || hostname):8000"
exec .venv-local/bin/uvicorn app.main:app --host "$HOST" --port 8000 --reload
