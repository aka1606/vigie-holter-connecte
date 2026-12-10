# Configuration

L'API se configure uniquement par variables d'environnement. En local, `serveur/api/dev.sh` les écrit dans `.env.dev` au premier lancement, avec des secrets générés pour le poste.

| Variable | Défaut | Rôle |
|---|---|---|
| `VIGIE_DATABASE_URL` | `sqlite:///./vigie.db` | base de données ; en production `postgresql+psycopg://…` |
| `VIGIE_DATA_KEY` | aucun, obligatoire | clé Fernet qui chiffre les secrets TOTP en base |
| `VIGIE_INGEST_TOKEN` | aucun, obligatoire | jeton que Node-RED présente sur `/internal/ttn/uplink` |
| `VIGIE_NODERED_DOWNLINK_URL` | `http://nodered:1880/vigie/downlink` | point d'entrée Node-RED pour les réglages à envoyer |
| `VIGIE_NODERED_TOKEN` | vide | jeton présenté par l'API à Node-RED |
| `VIGIE_PUBLIC_URL` | `https://localhost` | adresse du site, utilisée dans les mails |
| `VIGIE_SMTP_HOST`, `VIGIE_SMTP_PORT` | `mailpit`, `1025` | serveur d'envoi des mails |
| `VIGIE_MAIL_FROM` | `vigie@hopital.test` | expéditeur |
| `VIGIE_GARDE_EMAIL` | `garde@hopital.test` | boîte de la garde qui reçoit les escalades |
| `VIGIE_COOKIE_SECURE` | `1` | cookie `Secure` et préfixe `__Host-` ; à `0` seulement en local sans HTTPS |
| `VIGIE_SESSION_IDLE_MINUTES` | `30` | expiration après inactivité |
| `VIGIE_SESSION_MAX_HOURS` | `12` | durée maximale d'une session |
| `VIGIE_MAX_FAILED_LOGINS`, `VIGIE_LOCK_MINUTES` | `5`, `15` | verrouillage après échecs |
| `VIGIE_ESCALATION_MINUTES` | `15` | délai avant escalade à la garde et entre deux rappels |
| `VIGIE_SIGNAL_LOSS_MINUTES` | `25` | silence d'un holter avant l'alerte de perte de signal |
| `VIGIE_DOWNLINK_RETRY_MINUTES` | `30` | délai avant de renvoyer un réglage non confirmé |
| `VIGIE_JOBS_ENABLED` | `1` | active les tâches périodiques (désactivées dans les tests) |
| `VIGIE_DEV` | `0` | mode développement : documentation `/docs`, données de démonstration autorisées |
| `VIGIE_WEB_DIR` | `serveur/web/dist` | dossier du site construit, servi par l'API s'il existe |

Pour générer les secrets :

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"   # VIGIE_DATA_KEY
python -c "import secrets; print(secrets.token_urlsafe(32))"                               # jetons
```

Changer `VIGIE_DATA_KEY` rend illisibles les secrets TOTP existants : chaque médecin devra reconfigurer son second facteur (`PATCH /admin/users/{id}` avec `{"reset_mfa": true}`).
