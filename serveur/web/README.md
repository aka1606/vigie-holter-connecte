# Site du médecin

Application React et TypeScript construite avec Vite. Écrans : urgences, patients, dossier, journal, connexion avec second facteur et changement du mot de passe provisoire.

```bash
npm install
npm run dev     # http://127.0.0.1:5173, l'API doit tourner sur le port 8000
npm run build   # vérification des types puis construction de dist/, servi par l'API
```

Choix d'interface :

- fond sombre et chiffres en police à chasse fixe, sur le modèle des moniteurs de surveillance ;
- un seul code de couleur par niveau d'alerte (critique, importante, info, normal), toujours accompagné d'un libellé ;
- polices servies par le site lui-même, aucun appel à un service tiers ;
- textes contrastés à 4,5:1 au minimum, cibles d'au moins 40 px, annonces des confirmations aux lecteurs d'écran.
