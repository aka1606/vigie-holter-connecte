#!/usr/bin/env bash
# Double-clic depuis le Finder : lance Vigie en local, puis simule deux alertes.
cd "$(dirname "$0")"
( for _ in $(seq 1 180); do curl -sf http://127.0.0.1:8000/api/v1/health >/dev/null && break; sleep 1; done
  set -a; source .env.dev; set +a
  .venv-local/bin/python tools/simulate.py bradycardie 231
  .venv-local/bin/python tools/simulate.py tachycardie 207
  echo; .venv-local/bin/python tools/totp.py durand@vigie.test | head -1 ) &
exec ./dev.sh
