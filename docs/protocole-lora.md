# Protocole entre le holter et Vigie

## Arduino et Raspberry Pi (USB série, 115200 bauds)

| Sens | Ligne | Rôle |
|---|---|---|
| Arduino vers Pi | `E,<valeur>` | un échantillon de l'ECG lu sur A0, 360 fois par seconde |
| Pi vers Arduino | `TX,<octets>` | demande d'émission LoRa d'une trame |
| Arduino vers Pi | `DL,<basse>,<haute>` | limites reçues par downlink |
| Arduino vers Pi | `# ...` | message d'état (join, début et fin d'émission), ignoré par le service de mesure |

L'émission LoRa est bloquante sur le sketch actuel : la lecture de l'ECG s'interrompt quelques secondes pendant un envoi. Le service de la Pi devra suspendre sa surveillance de la liaison série entre `# TX debut` et `# TX fin`, sinon il croit la carte déconnectée. Une émission non bloquante est prévue.

## Trame montante (port 1, 6 octets)

| Octet | Contenu |
|---|---|
| 0 | bits 0-1 : type (0 périodique, 1 événement, 2 démarrage) ; bit 7 : rythme renforcé appliqué par le holter |
| 1 | fréquence cardiaque moyenne (bpm) |
| 2 | fréquence minimale sur la période |
| 3 | fréquence maximale sur la période |
| 4 | bits 0-1 : état (0 normal, 1 FC basse, 2 FC haute, 3 pas de signal) ; bit 2 : rythme irrégulier ; bit 3 : pause |
| 5 | 4 bits hauts : version des limites appliquées ; 4 bits bas : qualité du signal (0 à 15) |

Exemple : `01 24 22 27 01 1C` signifie événement, moyenne 36, minimum 34, maximum 39, FC basse, limites version 1, qualité 12.

Le bit 7 de l'octet 0 sert d'accusé pour le rythme d'envoi : tant que le holter ne l'annonce pas, le site affiche le réglage « en attente du holter ». L'API accepte encore l'ancien format de 3 octets (fréquence, code d'alerte, version) envoyé par le premier sketch.

Une trame de 6 octets en SF7 occupe environ 50 ms d'antenne. Au rythme d'un envoi toutes les 10 minutes, cela représente 144 trames et environ 7 s par jour, pour un quota de 30 s.

## Trames descendantes

| Port | Octets | Effet |
|---|---|---|
| 2 | `[basse, haute]` | nouvelles limites d'alarme |
| 3 | `[intervalle en minutes, durée en tranches de 10 min]` | rythme d'envoi ; une durée de 0 signifie sans limite |

The Things Network limite les downlinks à 10 par jour et par appareil. Un changement de limites remplace un réglage encore en attente au lieu de s'y ajouter, et l'API renvoie un réglage non confirmé au plus trois fois avant de lever une alerte « réglage non appliqué ».
