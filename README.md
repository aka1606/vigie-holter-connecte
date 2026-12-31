# Vigie : espace administrateur

Cette branche contient **uniquement la partie administrateur** de Vigie, la plateforme de télésurveillance par holter connecté. Le reste du projet est sur la branche [`main`](https://github.com/aka1606/vigie-holter-connecte/tree/main).

L'administrateur gère les comptes, les holters et les dossiers des patients. Il ne voit **aucune donnée médicale** : ni fréquence cardiaque, ni alerte, ni limite.

![Vue d'ensemble](docs/captures/admin/vue-d-ensemble.png)

*Toutes les captures montrent des données fictives.*

## Les écrans

### Vue d'ensemble

La page d'accueil, ci-dessus. Elle liste ce qui demande une action (compte verrouillé, holter silencieux, patient sans holter), avec un bouton qui mène directement au bon endroit, puis les chiffres du parc et les dernières actions.

### Comptes

![Liste des comptes](docs/captures/admin/comptes.png)

Créer un médecin ou un administrateur, corriger son nom ou son e-mail, déverrouiller, réinitialiser le mot de passe ou le code à six chiffres, désactiver et réactiver. Le mot de passe provisoire n'est affiché qu'une fois et doit être changé à la première connexion.

| Créer un compte | Gérer un compte |
|---|---|
| ![Formulaire de création](docs/captures/admin/compte-creer.png) | ![Actions sur un compte](docs/captures/admin/compte-gerer.png) |

### Holters

![Parc de holters](docs/captures/admin/holters.png)

Enregistrer un appareil, le renommer, voir s'il émet, le dissocier d'un patient ou le retirer du parc.

### Patients

![Liste des patients](docs/captures/admin/patients.png)

Créer un dossier, choisir le médecin référent et le holter, archiver et réactiver. Ce qui manque est signalé en orange.

| Gérer un holter | Modifier un patient |
|---|---|
| ![Actions sur un holter](docs/captures/admin/holter-gerer.png) | ![Fiche administrative d'un patient](docs/captures/admin/patient-modifier.png) |

### Journal

![Journal](docs/captures/admin/journal.png)

Chaque action est enregistrée en ajout seul. L'écran filtre par type et par auteur, et contrôle la chaîne d'empreintes qui révèle toute ligne falsifiée.

### Sur téléphone

<img src="docs/captures/admin/telephone.png" alt="Vue d'ensemble sur téléphone" width="280">

## Règles de sécurité

- Rien n'est supprimé : chaque action est réversible et inscrite au journal.
- Un médecin encore référent d'un patient actif ne peut pas être désactivé.
- Un holter porté par un patient ne peut pas être retiré du parc.
- Un patient ne peut pas être archivé tant qu'une alerte cardiaque attend une prise en charge.
- Un administrateur ne modifie pas son propre compte : un autre administrateur doit le faire.

Les raisons sont dans la [décision 0008](docs/decisions/0008-garde-fous-de-l-administration.md).

## Contenu de la branche

| Chemin | Rôle |
|---|---|
| [`serveur/web/src/pages/admin/`](serveur/web/src/pages/admin) | les cinq écrans (React, TypeScript) |
| [`serveur/api/app/routers/admin.py`](serveur/api/app/routers/admin.py) | les routes `/admin/…` (FastAPI), complétées à partir de la première version présente sur `main` |
| [`serveur/api/tests/test_administration.py`](serveur/api/tests/test_administration.py) | les 15 tests de cette partie |
| [`serveur/api/dev.ps1`](serveur/api/dev.ps1), [`lancer-vigie.cmd`](serveur/api/lancer-vigie.cmd) | lancement local sous Windows |
| [`integration/fichiers-communs.patch`](integration/fichiers-communs.patch) | les petits changements à faire dans les fichiers communs (menu, styles, modèle…) |
| [`docs/integration-admin.md`](docs/integration-admin.md) | le détail de ces changements et les points à discuter |
| [`docs/maquettes/admin.html`](docs/maquettes/admin.html) | la première maquette cliquable |

## Essayer

Cette partie s'appuie sur le reste de Vigie (connexion, base de données, styles) et ne se lance donc pas seule. Pour l'ajouter à une copie de `main`, dans une branche d'essai :

```bash
git fetch origin
git switch -c essai-admin origin/main
git checkout origin/espace-administrateur -- serveur docs integration
git apply integration/fichiers-communs.patch
```

Lancer ensuite `serveur/api/lancer-vigie.cmd` sous Windows, ou `make dev` ailleurs. Si le site a déjà été construit, le reconstruire avant avec `npm run build` dans `serveur/web`. Se connecter sur http://127.0.0.1:8000 avec `admin@vigie.test` : le mot de passe s'affiche au premier lancement. Le code à six chiffres s'obtient depuis `serveur/api` :

```bash
.venv-local/bin/python tools/totp.py admin@vigie.test          # Linux, macOS
.venv-local\Scripts\python tools\totp.py admin@vigie.test      # Windows
```

## État

Les 52 tests de l'API passent (37 existants et 15 nouveaux) et le site se construit, sur `main` au commit `428acc0`. Testé en local avec SQLite. Pas encore essayé avec un holter réel ni avec PostgreSQL.
