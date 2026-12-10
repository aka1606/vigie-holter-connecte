# Contribuer

## Organisation

- `main` doit toujours passer les tests. On travaille sur une branche (`api/rappels-garde`, `pi/trame-6-octets`…) et on fusionne par pull request.
- Chacun commite ses propres changements, avec son identité Git.
- Une pull request fait une seule chose et explique pourquoi.

## Messages de commit

En français, au présent, une ligne courte qui dit ce qui change (« Escalade immédiate si le mail au référent échoue »). Un paragraphe en dessous si le pourquoi n'est pas évident.

## Avant d'ouvrir une pull request

```bash
make test                         # tests de l'API
cd serveur/web && npm run build   # vérification des types et compilation du site
```

La CI relance les deux sur chaque pull request.

Une règle de surveillance (alerte, escalade, réglage) se modifie dans `serveur/api/app/services/monitoring.py`, avec un test dans `serveur/api/tests/`. Le format des trames se modifie dans `serveur/api/app/payload.py` et dans [docs/protocole-lora.md](docs/protocole-lora.md), en même temps que le code du holter.

## Ce qui ne doit jamais être commité

- secrets et clés : `.env*`, `secrets.h` (AppKey LoRaWAN), clés API The Things Network, `dev-secrets.json` ;
- bases de données locales (`*.db`) ;
- données de patients réelles. Le dépôt ne contient que des données de démonstration et des enregistrements publics.

Si un secret a été commité par erreur, il doit être révoqué et remplacé, même après suppression du fichier : il reste dans l'historique.

## Décisions d'architecture

Un choix structurant (nouvelle dépendance, changement de protocole, modèle de données) fait l'objet d'une fiche dans [docs/decisions/](docs/decisions/).
