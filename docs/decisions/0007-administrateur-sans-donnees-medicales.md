# 0007. Séparer l'administration des données médicales

Statut : acceptée, décembre 2026

## Contexte

Le RGPD impose de limiter l'accès aux données de santé aux personnes qui en ont besoin. L'administrateur gère les comptes et le matériel ; il ne soigne pas.

## Décision

L'administrateur crée les comptes, enregistre les holters, associe un holter à un patient et désigne le médecin référent. Il n'a accès ni aux alertes, ni aux trames, ni aux réglages, et le journal ne lui montre que les événements de comptes et de matériel. Un médecin ne peut pas se désigner lui-même référent d'un patient.

## Conséquences

- Les routes médicales exigent le rôle médecin, vérifié par des tests.
- L'administrateur ne peut pas diagnostiquer un problème d'alerte à partir des données : il passe par le médecin concerné.
