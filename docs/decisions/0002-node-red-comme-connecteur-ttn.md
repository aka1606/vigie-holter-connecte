# 0002. Node-RED comme simple connecteur vers The Things Network

Statut : acceptée, décembre 2026

## Contexte

Node-RED est l'outil vu en TP pour recevoir les messages de The Things Network en MQTT et envoyer des downlinks. La partie métier (alertes, escalade, comptes, journal) demande des tests automatisés, une gestion fine des droits et un code relisable.

## Décision

Node-RED ne fait que l'intégration : il s'abonne aux messages montants et les dépose sur `POST /internal/ttn/uplink` avec un jeton, et il publie chez The Things Network les réglages que l'API lui transmet. Il ne contient aucune règle de surveillance.

## Conséquences

- Toute la logique est dans l'API, testée et versionnée comme du code.
- Le flux Node-RED reste court et facile à remplacer, par exemple par un client MQTT intégré à l'API.
- Un intermédiaire de plus à surveiller et à sécuriser (jetons dans les deux sens).
