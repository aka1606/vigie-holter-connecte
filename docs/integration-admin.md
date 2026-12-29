# Espace administrateur : note d'intégration

Cette partie a été développée à part, à partir du commit `428acc0` de `vigie-holter-connecte`. Ce document sert à décider ensemble de son intégration.

## Ce qui est livré

| Écran | Contenu |
|---|---|
| Vue d'ensemble | ce qui demande une action, chiffres du parc, dernières actions |
| Comptes | création, correction, déverrouillage, mot de passe et code à réinitialiser, désactivation |
| Holters | enregistrement, renommage, état, dissociation, retrait du parc |
| Patients | création, référent, holter, téléphone, archivage et reprise |
| Journal | filtres par type et par auteur, contrôle de la chaîne d'empreintes |

## Fichiers communs modifiés

| Fichier | Changement |
|---|---|
| `api/app/routers/admin.py` | routes complétées, les anciennes gardent leur forme |
| `api/app/models.py` | colonne facultative `holters.retired_at`, ajoutée seule au démarrage |
| `api/app/services/monitoring.py` | ajout de `stop_follow_up`, appelée seulement à l'archivage |
| `api/app/routers/journal.py` | événement `holter_modifie` visible par l'administrateur |
| `api/app/main.py` | messages d'erreur en français pour les nouveaux champs |
| `web/src/main.tsx` | l'espace administrateur remplace la page d'attente |
| `web/src/components/Layout.tsx` | menu configurable, celui du médecin est inchangé |
| `web/src/lib/api.ts`, `lib/format.ts`, `styles.css` | ajouts |
| `web/src/pages/ChangePassword.tsx` | texte valable aussi après une réinitialisation |

Tout le reste est nouveau : `web/src/pages/admin/`, `api/tests/test_administration.py`, `api/dev.ps1`, `api/lancer-vigie.cmd`.

## Changements de comportement

- `PATCH /admin/users/{id}` refuse désormais son propre compte et la désactivation d'un médecin référent.
- Réinitialiser le second facteur ferme aussi les sessions ouvertes.
- Les garde-fous sont expliqués dans la [décision 0008](decisions/0008-garde-fous-de-l-administration.md).

## À discuter

Points remarqués dans la partie existante, laissés tels quels :

1. **Changement de holter.** Un holter associé à un patient n'a pas encore reçu ses limites, mais elles restent affichées « appliquées ». Faut-il les renvoyer automatiquement ?
2. **Holter réutilisé.** Associer un holter muet depuis longtemps lève une alerte « injoignable » à la vérification suivante, car le délai part de son dernier envoi et non de l'association.
3. **Expiration des sessions.** Les écrans s'actualisent seuls, ce qui compte comme une activité : la session n'expire pas après 30 minutes tant que l'onglet reste ouvert.

## Essayer

Sous Windows, double-cliquer sur `serveur/api/lancer-vigie.cmd` ; ailleurs, `make dev`. Si le site a déjà été construit, le reconstruire avant (`npm run build` dans `serveur/web`). Se connecter avec `admin@vigie.test`.
