#!/usr/bin/env bash
# Lance Vigie en local sur http://127.0.0.1:8000 (SQLite, sans Docker).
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
echo
echo "Documentation interactive : http://127.0.0.1:8000/docs"
exec .venv-local/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
