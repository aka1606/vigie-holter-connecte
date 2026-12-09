# Sécurité de Vigie

Vigie traite des données de santé. Les choix ci-dessous sont ceux du prototype ; la dernière section liste ce qu'il faudrait ajouter avant une mise en service réelle.

## Authentification

Connexion en deux étapes. Le mot de passe est vérifié avec argon2id. Si le compte n'existe pas, le serveur vérifie quand même un hachage factice pour que le temps de réponse ne révèle pas les adresses inscrites. Le second facteur est un code TOTP (RFC 6238) avec une tolérance d'un pas de 30 s. Le dernier pas accepté est mémorisé, ce qui empêche de rejouer un code intercepté.

Après 5 échecs consécutifs, au mot de passe ou au code, le compte est verrouillé pendant 15 minutes. Chaque échec est inscrit au journal.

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

## Échanges

L'API renvoie les en-têtes Content-Security-Policy, Strict-Transport-Security, X-Frame-Options, X-Content-Type-Options, Referrer-Policy et `Cache-Control: no-store` pour qu'aucune donnée médicale ne reste dans le cache du navigateur. Les polices sont servies par le site lui-même, sans appel à un service tiers.

Les mails d'alerte ne contiennent ni nom, ni valeur, ni identifiant de patient. Node-RED dépose les trames sur une route interne protégée par un jeton partagé, comparé en temps constant. La connexion vers The Things Network part du serveur (MQTT sur TLS) : aucun port entrant n'est nécessaire pour recevoir les mesures.

Côté radio, LoRaWAN chiffre la charge utile en AES-128 entre le holter et le serveur réseau. La passerelle de la fac relaie des trames qu'elle ne peut pas lire.

## À faire avant une mise en service

- hébergement chez un hébergeur certifié HDS et analyse d'impact (AIPD) ;
- rôles PostgreSQL séparés : l'application sans droit UPDATE ni DELETE sur le journal ;
- limitation du nombre de tentatives par adresse IP en plus du verrouillage par compte ;
- ancrage externe régulier de la dernière empreinte du journal ;
- chiffrement de bout en bout entre le holter et Vigie, au-dessus de LoRaWAN ;
- inventaire des dépendances (SBOM) et analyse des vulnérabilités des images Docker.
