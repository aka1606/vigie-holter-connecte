# 0001. Analyser l'ECG sur la Pi et n'envoyer que des résumés

Statut : acceptée, décembre 2026

## Contexte

L'ECG est échantillonné à 360 Hz, soit plus de 2 ko/s. LoRaWAN sur The Things Network limite chaque appareil à 30 s d'émission par jour et à 10 messages descendants. Une trame de 6 octets en SF7 occupe environ 50 ms d'antenne.

## Décision

La Raspberry Pi détecte les battements et calcule la fréquence cardiaque. Elle garde l'ECG complet en local. Le holter envoie une trame de 6 octets : type, fréquence moyenne, minimale et maximale, état, version des limites et qualité du signal. L'envoi est périodique (10 minutes, 5 en rythme renforcé) et immédiat en cas de changement d'état.

## Conséquences

- 144 trames par jour au rythme normal, environ 7 s d'antenne : la marge couvre le rythme renforcé et les alertes.
- Le serveur ne voit jamais le tracé ECG. Le médecin travaille sur la fréquence et sa tendance ; le tracé reste consultable sur l'interface locale de la Pi.
- La qualité de la détection sur la Pi conditionne toute l'alerte : elle doit être évaluée sérieusement.
