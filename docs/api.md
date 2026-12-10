# API

Toutes les routes sont préfixées par `/api/v1` et échangent du JSON. Hors `/internal`, l'authentification se fait par le cookie de session posé à la connexion.

Toute requête autre que `GET` doit porter l'en-tête `X-Vigie: 1` (protection CSRF). Les erreurs ont la forme `{"detail": "message en français"}`.

En mode développement (`VIGIE_DEV=1`), la documentation interactive est disponible sur `/docs`. Elle est désactivée sinon.

## Connexion

| Méthode | Route | Rôle | Effet |
|---|---|---|---|
| POST | `/auth/login` | public | vérifie e-mail et mot de passe, ouvre une session en attente du second facteur ; répond `{"mfa_enrolled": bool}` |
| POST | `/auth/mfa/setup` | session en attente | première connexion : génère le secret TOTP et renvoie l'URI `otpauth://` à afficher en QR code |
| POST | `/auth/mfa/verify` | session en attente | vérifie le code à 6 chiffres et remplace la session par une session complète ; indique `must_change_password` |
| POST | `/auth/password` | connecté | remplace le mot de passe (obligatoire après un mot de passe provisoire), ferme les autres sessions |
| GET | `/auth/me` | connecté | identité, rôle, disponibilité |
| POST | `/auth/logout` | connecté | révoque la session |

Tant que `must_change_password` est vrai, toutes les autres routes répondent 403.

## Médecin

| Méthode | Route | Effet |
|---|---|---|
| GET | `/alerts` | alertes ouvertes de ses patients et alertes déjà escaladées à la garde, triées par niveau puis par heure d'escalade |
| POST | `/alerts/{id}/ack` | prise en charge : `{"outcome": "appel_ras" \| "consultation" \| "urgences" \| "fausse_alerte" \| "autre", "note": "…"}` |
| GET | `/patients` | ses patients, avec dernière trame, état des réglages et alertes ouvertes |
| GET | `/patients/{id}` | dossier d'un de ses patients (404 pour un autre patient) |
| GET | `/patients/{id}/uplinks?start=…&end=…` | trames reçues sur une période de 31 jours au plus |
| PUT | `/patients/{id}/limits` | `{"low": 45, "high": 120}` : nouvelles limites (30-100 et 80-220, 20 bpm d'écart minimum), envoyées au holter |
| PUT | `/patients/{id}/rhythm` | `{"mode": "normal" \| "renforce", "duration_min": 60 \| 120 \| 360}` |
| POST | `/patients/{id}/transfers` | demande de transfert du suivi à un autre médecin |
| GET | `/transfers` | transferts reçus en attente |
| POST | `/transfers/{id}` | `{"accept": true}` ou `false` |
| PUT | `/me/availability` | `{"available": false}` : ses alertes ouvertes et les suivantes partent à la garde |
| GET | `/doctors` | autres médecins, pour choisir le destinataire d'un transfert |

## Journal

| Méthode | Route | Rôle | Effet |
|---|---|---|---|
| GET | `/audit?patient_id=…&event=…&start=…&end=…&limit=…` | connecté | entrées les plus récentes. Un médecin voit celles de ses patients et ses propres actions ; l'administrateur ne voit que les événements de comptes et de matériel |
| GET | `/audit/verify` | connecté | recalcule la chaîne : `{"intact": true, "entries": 312}` ou l'identifiant de la première entrée falsifiée |

## Administration

Réservé au rôle `admin`. Aucune de ces routes ne renvoie de donnée médicale.

| Méthode | Route | Effet |
|---|---|---|
| GET, POST | `/admin/users` | liste ; création d'un compte avec mot de passe provisoire renvoyé une seule fois |
| PATCH | `/admin/users/{id}` | `{"active": false}`, `{"unlock": true}`, `{"reset_mfa": true}` |
| GET, POST | `/admin/holters` | liste ; enregistrement d'un holter (DevEUI, identifiant TTN) |
| GET, POST | `/admin/patients` | liste ; création d'un patient |
| PATCH | `/admin/patients/{id}` | association d'un holter, désignation du médecin référent |

## Interne (Node-RED)

| Méthode | Route | Authentification | Effet |
|---|---|---|---|
| POST | `/internal/ttn/uplink` | `Authorization: Bearer <VIGIE_INGEST_TOKEN>` | dépôt d'un message montant de The Things Network, transmis tel quel par Node-RED |

Corps attendu (extrait du message TTN v3) :

```json
{
  "end_device_ids": { "device_id": "holter-231" },
  "uplink_message": {
    "f_port": 1,
    "f_cnt": 42,
    "frm_payload": "ASQiJwEc",
    "rx_metadata": [{ "rssi": -61, "snr": 8.5, "gateway_ids": { "gateway_id": "ttn-ceri-v3" } }]
  }
}
```

Réponses : `{"state": "fc_basse"}`, `{"ignored": "port"}` pour un autre port que 1, `{"ignored": "doublon"}` pour une trame déjà reçue. Si plusieurs passerelles ont reçu la trame, le RSSI et le SNR retenus sont ceux de la meilleure réception.

Pour les réglages, l'API appelle `VIGIE_NODERED_DOWNLINK_URL` avec `Authorization: Bearer <VIGIE_NODERED_TOKEN>` et le corps `{"device_id", "f_port", "frm_payload", "priority"}`, que Node-RED publie sur le topic `v3/<application>@ttn/devices/<device>/down/push`.
