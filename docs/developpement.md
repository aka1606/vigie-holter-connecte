# Développement

## Prérequis

- Python 3.10 ou plus récent
- Node.js 20 ou plus récent
- `make`

## Lancer en local

```bash
make dev
```

La commande construit le site, crée l'environnement Python dans `serveur/api/.venv-local`, écrit `serveur/api/.env.dev` avec des secrets générés pour le poste, remplit une base SQLite de démonstration et lance le serveur sur http://127.0.0.1:8000 avec rechargement automatique.

Comptes de démonstration (mot de passe affiché au lancement) :

| Compte | Rôle |
|---|---|
| `durand@vigie.test` | médecin référent des cinq patients de démonstration |
| `martin@vigie.test` | médecin sans patient, pour vérifier le cloisonnement |
| `admin@vigie.test` | administrateur |

Le code à six chiffres :

```bash
cd serveur/api && .venv-local/bin/python tools/totp.py durand@vigie.test
```

Pour repartir de zéro, supprimer `serveur/api/vigie-dev.db` et `serveur/api/dev-secrets.json`.

## Simuler le holter

`tools/simulate.py` envoie à l'API les messages que Node-RED transmettrait depuis The Things Network.

```bash
make demo                                                   # quatre alertes d'un coup
cd serveur/api && set -a && . ./.env.dev && set +a
.venv-local/bin/python tools/simulate.py bradycardie 231
.venv-local/bin/python tools/simulate.py tachycardie 207
.venv-local/bin/python tools/simulate.py retour 231         # retour dans les limites
.venv-local/bin/python tools/simulate.py limites 231 2      # le holter confirme la version 2 des limites
```

## Tests

```bash
make test
```

Les tests utilisent une base SQLite temporaire, un faux serveur de mail et un faux Node-RED. Ils couvrent les règles de surveillance de bout en bout à travers l'API : écrire le test d'une nouvelle règle à côté de ceux de `tests/test_surveillance.py` ou `tests/test_corrections.py`.

## Travailler sur le site

```bash
cd serveur/web
npm install
npm run dev        # http://127.0.0.1:5173, les appels /api sont redirigés vers l'API sur le port 8000
```

`npm run build` vérifie les types puis construit `dist/`, que l'API sert directement.

## Modifier le schéma de la base

Le prototype n'a pas encore de migrations versionnées. Au démarrage, l'API crée les tables manquantes et ajoute les colonnes facultatives qui n'existent pas encore. Une nouvelle colonne doit donc être facultative (`Optional[...]`) avec une valeur par défaut. Tout autre changement (renommage, contrainte, suppression) demande de recréer la base de développement.

## Où modifier quoi

| Besoin | Fichier |
|---|---|
| règle d'alerte, d'escalade, de rappel | `serveur/api/app/services/monitoring.py` |
| format d'une trame | `serveur/api/app/payload.py` et `docs/protocole-lora.md` |
| nouvelle route | `serveur/api/app/routers/` |
| configuration | `serveur/api/app/config.py` et `docs/configuration.md` |
| écran du site | `serveur/web/src/pages/` |
| libellé d'un événement du journal | `serveur/web/src/lib/format.ts` |
