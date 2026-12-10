# API Vigie

Serveur FastAPI : réception des trames, alertes et escalade, réglages des holters, comptes et journal. Il sert aussi le site du médecin une fois construit.

```bash
./dev.sh                                   # lancement local avec données de démonstration
.venv-local/bin/python -m pytest -q        # tests
```

- Organisation du code et règles : [docs/architecture.md](../../docs/architecture.md)
- Routes : [docs/api.md](../../docs/api.md)
- Variables d'environnement : [docs/configuration.md](../../docs/configuration.md)
