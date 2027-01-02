# Protocole entre le holter et Vigie

## Arduino et Raspberry Pi (USB série, 115200 bauds)

| Sens | Ligne | Rôle |
|---|---|---|
| Arduino vers Pi | `E,<valeur>` | un échantillon de l'ECG lu sur A0, 360 fois par seconde |
| Pi vers Arduino | `TX,<o0>,<o1>,<o2>,<o3>,<o4>,<o5>` | demande d'émission LoRa : les 6 octets de la trame montante (port 1) décrite plus bas, calculés par la Pi et envoyés tels quels par l'Arduino |
| Arduino vers Pi | `DL,<basse>,<haute>` | limites reçues par downlink |
| Arduino vers Pi | `# ...` | message d'état (join, début et fin d'émission), ignoré par le service de mesure |

Deux pannes sont distinguées. Si le holter émet encore mais ne voit plus de battement depuis 10 s (patch retiré, électrode décollée), il envoie le code 3 et Vigie lève « Électrodes décollées ». S'il n'émet plus rien (éteint, batterie, hors de portée), Vigie lève « Holter injoignable » après 25 minutes sans trame.

Fair use : le service compte ses envois par jour UTC et s'arrête avant 30 s d'émission (100 ms comptés par trame, soit 300 envois au plus). Côté Vigie, un holter ne reçoit pas plus de 10 réglages sur 24 h glissantes, renvois compris ; au-delà, le site refuse l'envoi et affiche le quota.

Le service de la Pi demande un envoi toutes les 10 minutes (pouls moyen), et tout de suite quand l'état change, avec au moins 1 minute entre deux envois. L'état se juge sur la médiane du pouls des 10 dernières secondes, et un changement (passage en alerte comme retour à la normale) n'est annoncé que s'il dure 10 s : un battement isolé, fréquent quand le rythme est irrégulier, ne déclenche ni n'éteint une alerte. Une trame d'alerte porte cette médiane ; une trame périodique en situation normale porte la moyenne depuis le dernier envoi. Il applique les seuils reçus par `DL` et les garde dans `data/seuils.json` ; leur version n'avance que si les valeurs changent, pour qu'un downlink renvoyé ne décale pas la numérotation.

L'émission LoRa est bloquante sur le sketch actuel : la lecture de l'ECG s'interrompt quelques secondes pendant un envoi ou un join. Le service suspend sa surveillance de la liaison série pendant ces moments. Si le join échoue, le sketch le retente toutes les 60 s et refuse les ordres d'envoi (`# TX ignore`) en attendant.

## Trame montante (port 1, 6 octets)

La Pi calcule les 6 octets ; l'Arduino les envoie sans les modifier. La fréquence de l'octet 1 est la moyenne depuis le dernier envoi, ou, pour un événement ou une alerte en cours, la médiane des 10 dernières secondes (la valeur qui justifie l'état annoncé). Pas encore calculés : rythme renforcé (bit 7 de l'octet 0), rythme irrégulier et pause (bits 2 et 3 de l'octet 4), qualité du signal (toujours 0).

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
