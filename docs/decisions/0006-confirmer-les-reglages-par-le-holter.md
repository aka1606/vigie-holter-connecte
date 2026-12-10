# 0006. Un réglage n'est appliqué que quand le holter le confirme

Statut : acceptée, décembre 2026

## Contexte

Un downlink LoRaWAN de classe A n'est délivré qu'après une émission de l'appareil, et sa réception n'est pas garantie. Afficher « appliqué » dès l'envoi tromperait le médecin sur les limites réellement surveillées.

## Décision

Chaque réglage reste « en attente du holter » jusqu'à ce qu'une trame montante annonce la valeur attendue : la version des limites (octet 5) ou le rythme renforcé (octet 0, bit 7). Sans confirmation, le réglage est renvoyé après 30 minutes, et une alerte « réglage non appliqué » est levée après trois envois.

## Conséquences

- Le site montre toujours l'état réel du holter.
- Le holter doit faire remonter ces informations dans chaque trame.
- Un nouveau réglage remplace celui qui attend encore, pour ne pas consommer les 10 downlinks quotidiens.
