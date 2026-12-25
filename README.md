# Vigie

[![CI](https://github.com/aka1606/vigie-holter-connecte/actions/workflows/ci.yml/badge.svg)](https://github.com/aka1606/vigie-holter-connecte/actions/workflows/ci.yml)

Télésurveillance cardiaque par LoRaWAN : un holter connecté qui analyse l'ECG chez le patient, et la plateforme web avec laquelle le médecin suit ses patients, reçoit les alertes et règle les holters à distance.

> ### [▶ Voir la démo 3D interactive](https://aka1606.github.io/vigie-holter-connecte/vue-3d/?demo)
> Le scénario de la soutenance en 2 minutes, dans le navigateur, sans rien installer : une FC haute part du holter, traverse LoRaWAN, TTN et Node-RED, ouvre une alerte dans Vigie, puis le réglage du médecin redescend jusqu'au holter, qui le confirme.

[![Démo 3D : du holter au médecin](docs/captures/vue-3d.gif)](https://aka1606.github.io/vigie-holter-connecte/vue-3d/?demo)

[Documentation](docs/README.md) · [Architecture](docs/architecture.md) · [API](docs/api.md) · [Sécurité](docs/securite.md) · [Journal des changements](CHANGELOG.md)

## Principe

La Raspberry Pi reçoit l'ECG à 360 Hz, détecte chaque battement et calcule la fréquence cardiaque sur place. L'ECG complet reste sur l'appareil. Toutes les 10 minutes, ou immédiatement en cas d'alerte, un résumé de 3 octets (fréquence, état, version des limites) part en LoRaWAN vers The Things Network. Vigie reçoit ces résumés, déclenche les alertes et les fait remonter à la garde de l'hôpital si personne ne les prend en charge.

Le médecin modifie les limites d'alarme ou le rythme d'envoi depuis son navigateur. Le réglage redescend jusqu'au holter, qui confirme dans sa trame suivante ce qu'il applique réellement. Tant que cette confirmation n'est pas arrivée, le site affiche « en attente du holter ».

Au rythme normal, le holter utilise environ 7 s de temps d'antenne par jour, pour un quota de 30 s chez The Things Network.

**État au 25 décembre 2026.** La chaîne complète fonctionne sur le matériel réel (simulateur, Arduino, Pi, passerelle de la faculté, TTN, Node-RED, Vigie) : alerte reçue dans Vigie et réglage confirmé par le holter en environ 2 minutes. Les essais continuent jusqu'à la soutenance du 5 janvier 2027, la version présentée pourra donc différer sur quelques points.

## Le site du médecin

![Page Urgences](docs/captures/urgences.png)

| | |
|---|---|
| ![Dossier patient](docs/captures/dossier.png) | ![Patients](docs/captures/patients.png) |
| ![Journal](docs/captures/journal.png) | ![Connexion](docs/captures/connexion.png) |

- **Urgences** : seulement les alertes ouvertes, triées par niveau puis par heure d'escalade, avec la fréquence cardiaque et ses limites d'alarme comme sur un moniteur. La prise en charge se fait en un clic en indiquant la conduite tenue (patient appelé, consultation programmée, orientation vers les urgences, fausse alerte).
- **Patients** : la dernière fréquence et la tendance sur 24 h de chaque patient suivi.
- **Dossier** : réglage des limites et du rythme d'envoi, tendance sur une période libre, historique de chaque trame avec le RSSI et le SNR de la liaison LoRa.
- **Journal** : chaque alerte, prise en charge, escalade, réglage et connexion, en ajout seul et vérifiable.

Une alerte non prise en charge en 15 minutes part à la garde, puis un rappel est envoyé toutes les 15 minutes tant qu'elle reste ouverte. Si le médecin référent se déclare absent, ou si son mail n'a pas pu être envoyé, la garde est prévenue tout de suite. Un holter silencieux depuis 25 minutes lève une alerte de perte de signal. Les mails ne contiennent aucune donnée médicale.

## Architecture

```mermaid
flowchart LR
    SIM[Simulateur ECG] -->|analogique| ARD[Arduino<br/>modem LoRa]
    ARD <-->|USB série| PI[Raspberry Pi<br/>détection du pouls]
    ARD <-.->|LoRa 868 MHz<br/>3 octets| TTN[The Things Network]
    TTN <-->|MQTT TLS| NR[Node-RED]
    NR <--> API[API Vigie<br/>FastAPI]
    API <--> DB[(Base de données<br/>SQLite en démo)]
    API --> MAIL[Mails d'alerte]
    WEB[Site du médecin<br/>React] <-->|HTTPS| API
```

Le détail (carte du code, règles respectées, séquences d'alerte et de réglage, modèle de données) est dans [docs/architecture.md](docs/architecture.md). Les choix structurants sont expliqués dans [docs/decisions/](docs/decisions/).

## Démarrage rapide

Prérequis : Python 3.10 ou plus récent, Node.js 20 ou plus récent, `make`.

```bash
make dev    # construit le site, prépare une base de démonstration et lance http://127.0.0.1:8000
make demo   # dans un second terminal : envoie des trames d'alerte comme le ferait Node-RED
make test   # tests de l'API
```

Au premier lancement, `make dev` génère des secrets propres au poste dans `serveur/api/.env.dev` (hors dépôt) et crée trois comptes de démonstration dont le mot de passe s'affiche dans le terminal. Le code à six chiffres s'obtient avec `serveur/api/.venv-local/bin/python serveur/api/tools/totp.py`.

## Sécurité

Les données traitées sont des données de santé. Les choix et l'analyse des menaces sont détaillés dans [docs/securite.md](docs/securite.md) ; pour signaler une faille, voir [SECURITY.md](SECURITY.md).

- Connexion en deux étapes : mot de passe argon2id puis code TOTP, sans rejeu possible du même code. Verrouillage de 15 minutes après 5 échecs. Mot de passe provisoire à remplacer à la première connexion.
- Sessions côté serveur (seule l'empreinte du jeton est stockée), 30 minutes d'inactivité et 12 heures au maximum, cookie `__Host-` HttpOnly, Secure, SameSite=Strict, protection CSRF par en-tête.
- Chaque médecin ne voit que ses patients. L'administrateur gère les comptes et les holters sans accès aux données médicales.
- Journal en ajout seul : trigger en base et chaîne d'empreintes SHA-256 qui désigne toute ligne modifiée.
- Réglages confirmés par le holter lui-même, jamais supposés appliqués.

## Structure du dépôt

```
holter/
  arduino/holter_lora/   sketch de la The Things Uno
  pi/detection/          détection des battements (Pan-Tompkins)
serveur/
  api/                   API FastAPI, logique de surveillance, tests
  web/                   site du médecin
docs/                    architecture, API, configuration, sécurité, décisions, vue 3D
```

Pour contribuer : [CONTRIBUTING.md](CONTRIBUTING.md) et [docs/developpement.md](docs/developpement.md).

## Tests et intégration continue

L'API a 37 tests : décodage des trames (ancien et nouveau format), quota de réglages, alerte électrodes, connexion (verrouillage, rejeu du code, protection CSRF, mot de passe provisoire), cloisonnement entre médecins, accès de l'administrateur, chaîne d'alerte et d'escalade, rappels, échec d'envoi des mails, confirmation des réglages, perte de signal, trames rejouées et falsification du journal. GitHub Actions lance ces tests et la compilation du site à chaque push.

## Détection du pouls

`holter/pi/detection/detect_pouls_v3.py` suit l'algorithme de Pan-Tompkins : filtre passe-bande 5-15 Hz, dérivée, mise au carré, intégration sur 150 ms, seuil adaptatif et recherche arrière des battements manqués. Une première évaluation sur les enregistrements en rythme sinusal du jeu de données donne une sensibilité de 98,8 % et une valeur prédictive positive de 98,4 % par rapport au détecteur xqrs. L'évaluation par rapport aux annotations de référence, sur des enregistrements pathologiques, est prévue.

## Feuille de route

Fait et testé sur le matériel :

- Chaîne complète simulateur, Arduino, Pi, LoRaWAN, TTN, Node-RED, Vigie, et retour des réglages jusqu'au holter
- Service de la Pi en Docker : détection en continu, politique d'envoi (10 min, alerte immédiate, garde-fous du quota TTN), application et confirmation des limites reçues
- Flux Node-RED entre The Things Network et l'API (montée et descente, jetons)
- Alerte « électrodes décollées » (code 3) et « holter injoignable », quota de 10 réglages par jour, liaison LoRa affichée en barres

Prévu d'ici la soutenance :

- Trame enrichie : FC moyenne, minimale et maximale (format de 6 octets, déjà décodé par Vigie)
- Rythme renforcé (port 3) côté holter et accusé de réception pour les trames d'alerte
- Essai des électrodes débranchées sur le montage réel et essai longue durée (taux de perte)
- Écrans d'administration, HTTPS et PostgreSQL
- Mot de passe sur l'éditeur Node-RED de la Pi, authentification Mosquitto, renouvellement des clés

Limites connues : l'émission LoRa est bloquante sur l'Arduino, qui cesse de lire l'ECG pendant 6 à 7 s à chaque envoi ; un réglage n'atteint le holter qu'après sa trame suivante (classe A) ; TTN déchiffre les trames et voit donc la fréquence cardiaque.

## Contexte

Projet réalisé dans le cadre de l'UCE Application IoT du master SYRIUS (CERI, Avignon Université), 2026-2027. Le simulateur ECG PicoECG-Sim est fourni par l'équipe pédagogique.
