# Flux Node-RED : TTN ⇄ Vigie

`vigie-ttn.json` est l'onglet « Vigie » du Node-RED qui tourne **côté serveur**, à côté de l'API (sur le Mac pour la démo). Le holter ne parle qu'à TTN par LoRa ; c'est ce Node-RED qui va chercher les trames chez TTN et qui lui confie les réglages à renvoyer au holter.

```
Arduino --LoRa--> passerelle --> TTN --MQTT--> Node-RED (serveur) --HTTP--> Vigie
Arduino <--LoRa-- passerelle <-- TTN <--MQTT-- Node-RED (serveur) <--HTTP-- Vigie
```

| Sens | Entrée | Sortie |
|---|---|---|
| Montée | uplinks TTN, MQTT `v3/+/devices/+/up` | `POST {VIGIE_URL}/api/v1/internal/ttn/uplink`, jeton `VIGIE_INGEST_TOKEN` |
| Descente | `POST /vigie/downlink` appelé par Vigie, jeton `VIGIE_NODERED_TOKEN` | MQTT `v3/{TTN_APP_ID}/devices/{id}/down/push` |

Le message TTN est transmis tel quel : Vigie lit `end_device_ids.device_id`, `f_port`, `f_cnt`, `frm_payload` et `rx_metadata` (RSSI, SNR, passerelle). Un downlink sans le bon jeton est refusé (401), un downlink mal formé aussi (422). Le Node-RED de la Raspberry (affichage local) n'est pas concerné.

## Installation sur le Mac

1. Node.js puis Node-RED : `brew install node` si `node -v` ne répond pas, puis `npm install -g node-red`.
2. Lancer Node-RED avec ses variables, dans un terminal dédié :
   ```
   cd ~/holter/serveur/api && set -a && source .env.dev && set +a
   VIGIE_URL=http://127.0.0.1:8000 TTN_APP_ID=aksel-missi@ttn node-red
   ```
   `.env.dev` fournit `VIGIE_INGEST_TOKEN` et `VIGIE_NODERED_TOKEN`, et indique déjà à Vigie l'adresse des downlinks (`http://127.0.0.1:1880/vigie/downlink`).
3. Ouvrir `http://127.0.0.1:1880`, menu, Importer, choisir `vigie-ttn.json`.
4. Ouvrir le nœud « TTN eu1 », onglet Sécurité : utilisateur `aksel-missi@ttn`, mot de passe une clé d'API TTN dédiée avec les droits « lire le trafic » et « écrire les downlinks ». Node-RED la range dans son fichier d'identifiants chiffré, pas dans le flux.
5. Déployer, puis lancer Vigie normalement (`./dev.sh`).

Tout reste sur `127.0.0.1` : seul Node-RED sort vers Internet, en MQTT chiffré (TLS, port 8883) vers TTN.

## Vérifier

- Nœud « POST Vigie » : statut vert « reçu par Vigie » à chaque trame.
- Dans Vigie, la fiche du patient 1 affiche la trame, avec le RSSI et le SNR de la passerelle.
- Un changement de limites dans Vigie fait passer le nœud « contrôler et publier » en bleu, puis le holter confirme la nouvelle version dans sa trame suivante.

## Limites connues

- Le sketch actuel envoie la trame de 3 octets (FC, code, version) : Vigie l'accepte, avec min = max = FC.
- Le sketch ne traite que le port 2 (limites). Le rythme renforcé (port 3) ne sera pas confirmé et finira en alerte « réglage non appliqué ».
- Node-RED et Vigie se parlent en HTTP sur la machine elle-même, protégés par les deux jetons. En production, ils seraient dans le même réseau Docker, derrière le proxy HTTPS.
