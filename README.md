# Vigie, holter connecté

Prototype de télésurveillance cardiaque réalisé pour l'UCE Application IoT du master SYRIUS (CERI, Avignon Université), année 2026-2027.

Le patient porte un holter à domicile. La Raspberry Pi détecte les battements dans l'ECG et calcule la fréquence cardiaque sur place. Toutes les 10 minutes, ou immédiatement en cas d'alerte, un résumé de 6 octets part en LoRaWAN vers The Things Network. Vigie, le serveur côté hôpital, reçoit ces résumés, déclenche les alertes et les fait remonter à la garde si personne ne les prend en charge. Le médecin règle les limites d'alarme depuis son navigateur et le réglage redescend jusqu'au holter.

L'ECG complet reste sur la Pi. Seuls les résumés traversent la radio, ce qui tient dans le quota d'émission de The Things Network (30 s par jour) : environ 7 s par jour au rythme normal.

![Page Urgences](docs/captures/urgences.png)

## Chaîne complète

```
Simulateur ECG (Raspberry Pi Pico)
   | signal analogique
Arduino The Things Uno (module LoRa RN2483)
   | USB série, 360 échantillons/s
Raspberry Pi : détection du pouls, stockage local, décision d'envoi
   | LoRa 868 MHz, trame de 6 octets
Passerelle LoRaWAN --> The Things Network
   | MQTT sur TLS (connexion sortante depuis le serveur)
Node-RED --> API Vigie (FastAPI) --> site du médecin (React)
```

Les réglages suivent le chemin inverse par downlink LoRaWAN de classe A : le message attend chez The Things Network que le holter émette, puis il est délivré dans sa fenêtre de réception. Le holter confirme la nouvelle version des limites dans la trame suivante, et le site passe alors de « en attente » à « appliquées ».

Le format exact des trames est décrit dans [docs/protocole-lora.md](docs/protocole-lora.md).

## Le site du médecin

| | |
|---|---|
| ![Dossier patient](docs/captures/dossier.png) | ![Patients](docs/captures/patients.png) |
| ![Journal](docs/captures/journal.png) | ![Connexion](docs/captures/connexion.png) |

- **Urgences** : uniquement les alertes ouvertes, triées par niveau (critique, importante) puis par heure d'escalade. La fréquence cardiaque s'affiche avec ses limites d'alarme, comme sur un moniteur de surveillance. La prise en charge se fait en un clic en indiquant la conduite tenue : patient appelé sans suite, consultation programmée, orientation vers les urgences, fausse alerte.
- **Patients** : tous les patients suivis, avec la dernière fréquence cardiaque et la tendance sur 24 h (un trait par envoi, du minimum au maximum, et la moyenne).
- **Dossier** : réglage des limites et du rythme d'envoi, tendance sur une période libre (début et fin), historique de chaque envoi avec le RSSI et le SNR de la liaison LoRa. Le cœur en 3D bat au rythme de la dernière fréquence moyenne reçue.
- **Journal** : chaque alerte, prise en charge, escalade et modification de réglage, horodatée et signée par une chaîne d'empreintes.

Règles de surveillance :

- une alerte non prise en charge au bout de 15 minutes est envoyée à la garde de l'hôpital ;
- si le médecin référent s'est déclaré absent, la garde est prévenue tout de suite ;
- un holter silencieux depuis 25 minutes déclenche une alerte de perte de signal ;
- le rythme renforcé (un envoi toutes les 5 minutes) est limité dans le temps et le holter revient seul au rythme normal.

Les mails d'alerte ne contiennent aucune donnée médicale, seulement un lien vers le site.

## Sécurité

Les données traitées sont des données de santé. Les choix sont détaillés dans [docs/securite.md](docs/securite.md). En résumé :

- connexion en deux étapes : mot de passe haché avec argon2id, puis code TOTP (application d'authentification) ; un code déjà utilisé est refusé ;
- verrouillage du compte pendant 15 minutes après 5 échecs, même réponse que le compte existe ou non ;
- sessions stockées côté serveur (seule l'empreinte du jeton est en base), expiration après 30 minutes d'inactivité et 12 heures au maximum, cookie `__Host-` HttpOnly, Secure, SameSite=Strict ;
- chaque médecin ne voit que ses patients ; l'administrateur gère les comptes et les holters mais n'a pas accès aux données médicales ;
- journal en ajout seul, protégé par un trigger en base et vérifiable par une chaîne SHA-256 : une ligne modifiée directement en base est détectée ;
- secret TOTP chiffré en base, en-têtes CSP, HSTS et `Cache-Control: no-store` ;
- l'entrée réservée à Node-RED exige un jeton, comparé en temps constant.

## Détection du pouls

`holter/pi/detection/` contient la détection des battements utilisée sur la Pi, basée sur l'algorithme de Pan-Tompkins (filtre passe-bande 5-15 Hz, dérivée, mise au carré, intégration, seuil adaptatif, recherche arrière). La version 3 a été évaluée sur les enregistrements en rythme sinusal normal du jeu de données fourni : sensibilité de 98,8 % et valeur prédictive positive de 98,4 % par rapport au détecteur xqrs de la bibliothèque wfdb.

## Arborescence

```
holter/
  arduino/holter_lora/   sketch de la The Things Uno, modem LoRa piloté par la Pi
  pi/detection/          détection du pouls, versions successives
serveur/
  api/                   API FastAPI, logique de surveillance, tests
  web/                   site du médecin (React, TypeScript, Vite)
docs/                    protocole LoRa, sécurité, captures d'écran
```

## Lancer en local

Prérequis : Python 3.10 ou plus récent et Node.js 20 ou plus récent.

```bash
cd serveur/web && npm install && npm run build
cd ../api && ./dev.sh
```

`dev.sh` crée l'environnement Python, génère des secrets propres au poste dans `.env.dev` (hors dépôt), remplit une base de démonstration (trois comptes, cinq patients, 24 h d'historique) et lance le serveur sur http://127.0.0.1:8000. Le code à six chiffres des comptes de démonstration s'obtient avec `tools/totp.py`.

Pour simuler les trames que Node-RED transmet depuis The Things Network :

```bash
set -a; source .env.dev; set +a
.venv-local/bin/python tools/simulate.py demo
```

## Tests

```bash
cd serveur/api && .venv-local/bin/python -m pytest
```

Les tests couvrent le décodage des trames, la connexion (verrouillage, rejeu du code TOTP, protection CSRF), le cloisonnement entre médecins, la chaîne d'alerte et d'escalade, la confirmation des limites par le holter, la perte de signal et la détection d'une falsification du journal.

## Avancement

Fait : chaîne de mesure et détection du pouls, liaison LoRa avec The Things Network dans les deux sens, API, site du médecin, journal.

En cours : flux Node-RED entre The Things Network et l'API, passage de la Pi à la trame de 6 octets, déploiement avec Docker Compose (PostgreSQL, Mailpit, Node-RED, reverse proxy HTTPS), écrans d'administration.

## Vue 3D interactive

[![Vue 3D du système](docs/captures/vue-3d.gif)](https://aka1606.github.io/vigie-holter-connecte/vue-3d/)

**[Ouvrir la vue 3D interactive](https://aka1606.github.io/vigie-holter-connecte/vue-3d/)**

Une maquette 3D du système, du simulateur jusqu'au téléphone du médecin, avec cinq scénarios guidés pas à pas : journée normale, alerte de FC basse, escalade à la garde, changement des limites à distance et surveillance renforcée. On fait tourner la scène à la souris, on clique sur un appareil pour voir son rôle, et les messages circulent avec la couleur de leur type (ECG local, montée, alerte, réglage).

Elle tient dans une seule page sans serveur ni dépendance externe : elle est publiée avec GitHub Pages, et ouvrir `docs/vue-3d/index.html` dans un navigateur suffit aussi. Les bibliothèques three.js et OrbitControls (licence MIT) sont incluses dans `docs/vue-3d/lib/`.
