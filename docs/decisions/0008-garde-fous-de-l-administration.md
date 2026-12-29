# 0008. Garde-fous de l'espace administrateur

Statut : proposée, décembre 2026 (à valider ensemble avant l'intégration)

## Contexte

Une action administrative peut couper la surveillance d'un patient sans que personne ne s'en aperçoive : compte désactivé, holter retiré, dossier archivé. L'administrateur ne voit pas les alertes (décision 0007) et ne peut donc pas juger lui-même du risque.

## Décision

- Rien n'est supprimé. Un compte se désactive, un holter se retire, un patient s'archive, et chaque action est réversible et inscrite au journal.
- Un médecin encore référent d'un patient actif ne peut pas être désactivé.
- Un holter porté ne peut pas être retiré du parc.
- Un patient ne peut pas être archivé tant qu'une alerte cardiaque n'est pas prise en charge. Le message reste neutre et ne révèle pas l'alerte. Les alertes techniques, sans objet après l'archivage, sont closes.
- Un administrateur ne modifie pas son propre compte : il en reste donc toujours un d'actif.
- Le numéro de téléphone n'est jamais écrit dans le journal, qui est ineffaçable.

## Conséquences

- La table `holters` gagne une colonne facultative, `retired_at`.
- Il faut deux administrateurs pour réinitialiser les accès de l'un d'eux.
- Le refus d'archiver laisse deviner qu'un suivi est en cours, sans en donner la raison.
