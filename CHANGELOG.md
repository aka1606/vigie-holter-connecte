# Journal des changements

## 10 décembre 2026

Corrections après relecture critique du serveur et du site.

- Rythme d'envoi : le passage en rythme renforcé n'est plus considéré comme appliqué tant que le holter ne l'annonce pas dans sa trame (octet 0, bit 7). Sans confirmation, le réglage est renvoyé, puis une alerte « réglage non appliqué » est levée.
- Mails : un échec d'envoi au référent fait partir l'alerte à la garde immédiatement, et un échec d'envoi à la garde est retenté à chaque passage des tâches.
- Garde : rappel toutes les 15 minutes tant qu'une alerte escaladée reste ouverte.
- Absence : un médecin qui se déclare absent envoie ses alertes déjà ouvertes à la garde.
- Perte de signal : aussi détectée pour un holter qui n'a encore jamais émis.
- Trames rejouées (même compteur, même contenu, moins d'une heure) ignorées.
- Référent : seul l'administrateur le désigne, la prise en charge d'un patient par un médecin a été retirée.
- Comptes : le mot de passe provisoire donné par l'administrateur doit être changé à la première connexion, avec une page dédiée sur le site.
- Tâches périodiques exécutées hors de la boucle asyncio, avec un verrou PostgreSQL pour éviter les doublons entre plusieurs instances.
- Journal : l'administrateur ne voit plus que les événements de comptes et de matériel.
- Dépôt : intégration continue (tests de l'API et compilation du site), `Makefile`, artefact de compilation retiré.
- Documentation : architecture avec diagrammes, référence de l'API, configuration, guide de développement, analyse des menaces STRIDE de la partie serveur, sept fiches de décision d'architecture, `SECURITY.md`, `CONTRIBUTING.md`, modèles de tickets et de pull request.

## 9 décembre 2026

- API : modèle de données, connexion avec MFA, alertes, escalade, journal chaîné.
- Site du médecin : urgences, patients, dossier, journal.
- Prise en charge avec conduite tenue, réglages visibles dans le dossier, messages d'erreur en français.
- L'administrateur n'a plus accès aux données médicales.
- Documentation, captures et vue 3D interactive.
