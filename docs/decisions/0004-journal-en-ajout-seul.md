# 0004. Journal en ajout seul, chaîné par empreintes

Statut : acceptée, décembre 2026

## Contexte

En télésurveillance, il faut pouvoir prouver qui a été prévenu, quand, et ce qui a été fait. Un journal modifiable n'a aucune valeur de preuve, y compris face à un administrateur de la base.

## Décision

Chaque événement est inscrit dans `audit_log` avec l'empreinte SHA-256 de l'entrée précédente. Trois protections se cumulent : l'application ne fait que des insertions, un trigger refuse mises à jour et suppressions, et `/audit/verify` recalcule la chaîne pour désigner une ligne falsifiée.

## Conséquences

- L'écriture du journal est sérialisée (verrou consultatif sous PostgreSQL) pour que la chaîne reste linéaire.
- Une personne qui contrôle la base peut retirer le trigger et recalculer toute la chaîne. La parade prévue est d'exporter régulièrement la dernière empreinte hors du serveur.
- Pas de clé étrangère depuis le journal : une entrée reste lisible si le compte ou le patient disparaît.
