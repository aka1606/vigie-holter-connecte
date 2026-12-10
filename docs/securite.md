# Sécurité de Vigie

Vigie traite des données de santé. Les choix ci-dessous sont ceux du prototype ; la dernière section liste ce qu'il faudrait ajouter avant une mise en service réelle.

## Authentification

Connexion en deux étapes. Le mot de passe est vérifié avec argon2id. Si le compte n'existe pas, le serveur vérifie quand même un hachage factice pour que le temps de réponse ne révèle pas les adresses inscrites. Le second facteur est un code TOTP (RFC 6238) avec une tolérance d'un pas de 30 s. Le dernier pas accepté est mémorisé, ce qui empêche de rejouer un code intercepté.

Après 5 échecs consécutifs, au mot de passe ou au code, le compte est verrouillé pendant 15 minutes. Chaque échec est inscrit au journal.

Un compte créé par l'administrateur reçoit un mot de passe provisoire. Tant qu'il n'est pas remplacé, le compte n'a accès qu'à la page de changement de mot de passe. Le nouveau mot de passe doit faire au moins 12 caractères et mélanger trois types de caractères, et son enregistrement ferme les autres sessions ouvertes.

Le secret TOTP est chiffré en base avec Fernet (AES-128-CBC et HMAC-SHA256). La clé est fournie par variable d'environnement et n'est jamais dans la base.

## Sessions

Le navigateur reçoit un jeton aléatoire de 256 bits ; la base ne stocke que son empreinte SHA-256. Une session expire après 30 minutes sans activité et au bout de 12 heures dans tous les cas. Une nouvelle session est créée une fois le second facteur validé, l'ancienne est révoquée. La désactivation d'un compte révoque toutes ses sessions.

Le cookie porte le préfixe `__Host-` et les attributs HttpOnly, Secure et SameSite=Strict. Toute requête qui modifie des données doit en plus porter l'en-tête `X-Vigie`, qu'un autre site ne peut pas ajouter sans passer par une pré-requête CORS que l'API refuse.

## Autorisations

Un médecin ne voit que les patients dont il est référent. Pour un dossier qui n'est pas le sien, l'API répond 404 et non 403, pour ne pas confirmer son existence. Tout médecin peut prendre en charge une alerte déjà escaladée à la garde.

L'administrateur crée les comptes, enregistre les holters et désigne le référent de chaque patient. Il n'a accès ni aux alertes, ni aux mesures, ni aux courbes.

## Journal

Chaque événement (alerte, prise en charge, escalade, réglage, connexion) est inscrit dans `audit_log` avec l'empreinte de l'entrée précédente. La table est protégée à trois niveaux :

1. l'application n'utilise que des insertions ;
2. un trigger refuse toute mise à jour ou suppression, y compris en SQL direct ;
3. la route `/audit/verify` recalcule la chaîne : une ligne modifiée après la suppression du trigger est détectée et désignée.

## Fiabilité des alertes

Une alerte qui n'a pas pu être signalée est traitée comme une alerte non prise en charge. Si le mail au référent échoue, la garde est prévenue tout de suite ; si le mail à la garde échoue, il est renvoyé à chaque passage des tâches périodiques (toutes les 30 s). Tant qu'une alerte escaladée reste ouverte, la garde reçoit un rappel toutes les 15 minutes. Un médecin qui se déclare absent fait partir ses alertes déjà ouvertes à la garde.

Un réglage envoyé au holter n'est jamais considéré comme appliqué sans confirmation dans une trame montante. Après trois envois sans confirmation, une alerte « réglage non appliqué » est levée.

## Échanges

L'API renvoie les en-têtes Content-Security-Policy, Strict-Transport-Security, X-Frame-Options, X-Content-Type-Options, Referrer-Policy et `Cache-Control: no-store` pour qu'aucune donnée médicale ne reste dans le cache du navigateur. Les polices sont servies par le site lui-même, sans appel à un service tiers.

Les mails d'alerte ne contiennent ni nom, ni valeur, ni identifiant de patient. Node-RED dépose les trames sur une route interne protégée par un jeton partagé, comparé en temps constant. La connexion vers The Things Network part du serveur (MQTT sur TLS) : aucun port entrant n'est nécessaire pour recevoir les mesures.

Côté radio, LoRaWAN chiffre la charge utile en AES-128 entre le holter et le serveur réseau. La passerelle de la fac relaie des trames qu'elle ne peut pas lire.

## Analyse des menaces (partie serveur)

Méthode STRIDE appliquée aux échanges de la partie serveur : site du médecin, API, Node-RED, base de données et messagerie. La partie holter (Arduino, Pi, radio) fait l'objet d'une analyse séparée.

| Menace | Exemple | Mesure en place | Reste à faire |
|---|---|---|---|
| Usurpation d'identité | vol du mot de passe d'un médecin | second facteur TOTP, verrouillage après 5 échecs, pas de rejeu du code | clés d'accès résistantes à l'hameçonnage |
| Usurpation d'identité | faux Node-RED qui injecte des trames | jeton partagé comparé en temps constant | réseau interne isolé, rotation du jeton |
| Falsification | modification d'une prise en charge après coup | journal en ajout seul, trigger, chaîne d'empreintes | ancrage externe de la dernière empreinte |
| Falsification | réglage modifié par un autre site (CSRF) | cookie SameSite=Strict et en-tête `X-Vigie` obligatoire | |
| Répudiation | « je n'ai jamais reçu l'alerte » | chaque mail, escalade, rappel et prise en charge est journalisé avec son heure | accusé de lecture des mails |
| Divulgation | lecture du dossier d'un patient suivi par un autre médecin | contrôle du référent sur chaque route, réponse 404 | |
| Divulgation | données de santé dans un mail ou dans le cache du navigateur | mails sans donnée médicale, `Cache-Control: no-store` | |
| Divulgation | fuite de la base | secret TOTP chiffré, mots de passe en argon2id, seule l'empreinte des jetons de session est stockée | chiffrement des données au repos chez l'hébergeur |
| Déni de service | essais de mot de passe en masse | verrouillage par compte | limitation par adresse IP |
| Déni de service | trames rejouées en boucle | trames en double ignorées | quota par holter |
| Élévation de privilèges | un médecin s'attribue un patient | seul l'administrateur désigne le référent | |
| Élévation de privilèges | l'administrateur lit des données médicales | routes médicales réservées au rôle médecin, journal filtré | |

## À faire avant une mise en service

- hébergement chez un hébergeur certifié HDS et analyse d'impact (AIPD) ;
- rôles PostgreSQL séparés : l'application sans droit UPDATE ni DELETE sur le journal ;
- migrations de schéma versionnées ;
- limitation du nombre de tentatives par adresse IP en plus du verrouillage par compte ;
- ancrage externe régulier de la dernière empreinte du journal ;
- chiffrement de bout en bout entre le holter et Vigie, au-dessus de LoRaWAN ;
- inventaire des dépendances (SBOM) et analyse des vulnérabilités des images Docker.
