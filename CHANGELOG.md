# Journal des changements

## 2 janvier 2027

- Raspberry : l'état (normal, FC basse, FC haute) se juge sur la médiane du pouls des 10 dernières secondes au lieu du dernier battement. Un changement d'état doit durer 10 s dans les deux sens. Corrige les alertes qui s'allumaient et s'éteignaient sur un rythme irrégulier, et les trames « normal » qui portaient une moyenne au-dessus de la limite.
- Tests de la décision d'envoi LoRa (`holter/pi/app/tests/test_radio.py`).
- Trame montante de 6 octets : la Pi envoie le type (périodique, événement, démarrage), la FC, le minimum et le maximum depuis le dernier envoi, l'état et la version des limites. Le sketch envoie les octets fournis par la Pi et accepte encore l'ancien ordre de 3 octets. Vigie décodait déjà ce format et affiche le minimum et le maximum dans la fiche.
- Raspberry : plus de fausse alerte « électrodes » juste après un join ou une reconnexion série. Pendant un join ou un envoi, l'Arduino ne lit plus l'ECG ; le délai de 10 s sans battement repart de zéro quand l'ECG reprend.

## 15 décembre 2026

- Données de démonstration réduites à trois patients : 1 (holter réel), 231 et 207.
- Raspberry : le code du service (`holter/pi/app`) entre dans le dépôt. Le service commande maintenant les envois LoRa (toutes les 10 min et sur changement d'état), applique et garde les seuils reçus de TTN, affiche les messages de l'Arduino et ne coupe plus la liaison série pendant un envoi ou un join.
- Électrodes décollées : le holter qui émet sans détecter de battement (code 3) lève une alerte « Électrodes décollées », distincte de « Holter injoignable » (plus aucune trame).
- Fair use TTN : la Pi plafonne ses envois à 30 s d'émission par jour ; Vigie refuse au-delà de 10 réglages par holter sur 24 h et affiche le compteur dans la configuration du holter.
- Liaison LoRa affichée en barres de réseau (RSSI et SNR combinés), dans la fiche et sur la page Patients.
- Sketch Arduino : si le join TTN échoue, nouvel essai automatique toutes les 60 s ; un ordre d'envoi reçu avant le join est ignoré au lieu de bloquer l'ECG.
- Node-RED : flux `serveur/nodered/vigie-ttn.json` (uplinks TTN vers l'API, downlinks de l'API vers TTN avec contrôle du jeton) et sa notice : il tourne côté serveur, à côté de l'API.
- `dev.sh` : `VIGIE_HOST=0.0.0.0` permet d'ouvrir l'API au réseau local si besoin (désactivé par défaut).
- Urgences : la ligne entière ouvre la fiche du patient, le bouton « Prendre en charge » est retiré de la liste. Filtres par gravité, état de l'escalade en texte, valeur qui a déclenché l'alerte comparée à la limite.
- Médecin de garde : pour une alerte escaladée d'un patient qu'il ne suit pas (dossier non accessible), la prise en charge reste possible depuis la liste. L'API indique ce cas avec le champ `mine` de `/alerts`.
- Fiche patient en trois zones : vue clinique (FC du dernier envoi avec son âge, signalée si l'envoi est en retard, min–max de l'envoi, moyenne et extrêmes de la période, liaison LoRa, prise en charge), tendance (axes, limites chiffrées, dernier envoi marqué, légende) et configuration du holter repliable, dont l'état de synchronisation reste visible fermé.
- Cœur 3D : il bat au rythme du dernier envoi quand la mesure est récente. Si l'envoi est en retard ou le signal perdu, il reste affiché, grisé et immobile.
- Prise en charge : formulaire dans la fiche, choix obligatoire signalé, note sur plusieurs lignes, confirmation avant d'abandonner une saisie, confirmation affichée après validation.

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
