# Commandes courantes. `make help` pour la liste.
.PHONY: help web dev test demo

help:
	@echo "make web    construit le site du médecin (serveur/web/dist)"
	@echo "make dev    lance Vigie en local sur http://127.0.0.1:8000 avec des données de démonstration"
	@echo "make test   lance les tests de l'API"
	@echo "make demo   envoie au serveur local les trames d'alerte de démonstration"

web:
	cd serveur/web && npm install --no-audit --no-fund && npm run build

dev: web
	cd serveur/api && ./dev.sh

test:
	cd serveur/api && .venv-local/bin/python -m pytest -q

demo:
	cd serveur/api && set -a && . ./.env.dev && set +a && .venv-local/bin/python tools/simulate.py demo
