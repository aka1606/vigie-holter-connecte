#!/usr/bin/env bash
# Double-clic depuis le Finder : lance le Node-RED connecteur TTN ⇄ Vigie sur http://127.0.0.1:1880
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

if ! command -v node >/dev/null; then
  echo "Node.js absent : installation avec Homebrew..."
  brew install node
fi
if [ ! -x .runtime/node_modules/.bin/node-red ]; then
  echo "Installation de Node-RED (une seule fois, dans serveur/nodered/.runtime)..."
  mkdir -p .runtime && npm install --prefix .runtime --no-fund --no-audit node-red@4
fi

USERDIR="$PWD/.node-red"
mkdir -p "$USERDIR"
[ -f "$USERDIR/flows.json" ] || cp vigie-ttn.json "$USERDIR/flows.json"   # premier lancement : flux importé
cp settings.js "$USERDIR/settings.js"

# Jetons partagés avec Vigie (même fichier .env.dev que l'API)
set -a; source ../api/.env.dev; set +a
export VIGIE_URL="http://127.0.0.1:8000" TTN_APP_ID="aksel-missi@ttn"

echo
echo "Node-RED : http://127.0.0.1:1880  (Ctrl+C pour arrêter)"
exec .runtime/node_modules/.bin/node-red --userDir "$USERDIR" --settings "$USERDIR/settings.js"
