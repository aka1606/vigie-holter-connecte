# Architecture

Ce document décrit comment Vigie est découpé et quelles règles le code respecte. Il change rarement ; le détail de chaque module est dans le code.

## Vue d'ensemble

```mermaid
flowchart LR
    subgraph Domicile["Chez le patient"]
        SIM[Simulateur ECG] -->|analogique| ARD[Arduino<br/>The Things Uno]
        ARD <-->|USB série| PI[Raspberry Pi<br/>détection du pouls]
    end
    subgraph Reseau["Réseau LoRaWAN"]
        GW[Passerelle] <--> TTN[The Things Network]
    end
    subgraph Hopital["Côté hôpital"]
        NR[Node-RED] -->|POST /internal/ttn/uplink| API[API Vigie]
        API -->|downlink| NR
        API <--> DB[(PostgreSQL)]
        API -->|SMTP| MAIL[Messagerie]
        WEB[Site du médecin] <-->|HTTPS /api/v1| API
    end
    ARD <-.->|LoRa 868 MHz| GW
    TTN <-->|MQTT TLS| NR
```

Le holter n'envoie que des résumés de 6 octets. Tout ce que voit le médecin est construit à partir de ces résumés : il n'y a pas d'ECG brut côté serveur.

## Carte du code (serveur)

`serveur/api/app/`

- `main.py` : création de l'application, en-têtes de sécurité, message d'erreur de validation lisible, boucle des tâches périodiques, service des fichiers du site.
- `config.py` : toute la configuration, lue dans les variables `VIGIE_*` (voir [configuration.md](configuration.md)).
- `db.py` : connexion à la base, création des tables, triggers qui protègent le journal, ajout des colonnes nouvelles.
- `models.py` : les tables. `Patient` porte l'état des réglages (`thr_state`, `rhythm_state`), `Alert` porte tout le cycle de vie d'une alerte.
- `payload.py` : format binaire des trames montantes et descendantes. C'est le seul endroit qui connaît les octets.
- `services/monitoring.py` : la logique de surveillance. Traitement d'une trame, création et notification des alertes, escalade, rappels, envoi et confirmation des réglages, tâches périodiques (`tick`).
- `audit.py` : écriture et vérification du journal chaîné.
- `security.py` : hachage des mots de passe, TOTP, jetons de session, chiffrement du secret TOTP.
- `deps.py` : dépendances FastAPI communes (session, rôles, protection CSRF, cookie).
- `mailer.py` : envoi des mails d'alerte.
- `routers/` : les routes, regroupées par usage. `auth` (connexion), `care` (médecin), `journal`, `admin`, `internal` (Node-RED).
- `seed.py` : données de démonstration, refusé hors mode développement.

`serveur/web/src/`

- `pages/` : un fichier par écran (`Urgences`, `Patients`, `Dossier`, `Journal`, `Login`, `ChangePassword`).
- `components/` : éléments réutilisés. `Trend` (courbe de tendance), `BigRate` (fréquence et limites d'alarme), `AckPanel` (prise en charge), `Settings` (réglages du holter), `Heart3D`.
- `lib/api.ts` : appels à l'API et types des réponses. `lib/auth.tsx` : session et rechargement périodique. `lib/format.ts` : heures et libellés.

## Règles que le code respecte

- **Les routes ne contiennent pas de logique métier.** Elles vérifient les droits, valident l'entrée et appellent `services/monitoring.py`. Une règle de surveillance se modifie à un seul endroit.
- **Toute action qui change l'état d'un patient ou d'une alerte écrit dans le journal**, dans la même transaction que le changement.
- **Rien n'est supprimé ni modifié dans `audit_log`.** Le code n'y fait que des insertions ; la base le garantit aussi.
- **Un réglage n'est appliqué que quand le holter le dit.** `thr_state` et `rhythm_state` passent à `applied` uniquement sur une trame montante qui annonce la valeur attendue.
- **L'administrateur ne lit aucune donnée médicale.** Les routes de `care` exigent le rôle médecin ; le journal ne lui montre que les événements de comptes et de matériel.
- **Les mails ne contiennent aucune donnée de santé.**
- **Les heures sont stockées en UTC sans fuseau** et converties en heure locale par le site.

## Cycle de vie d'une alerte

```mermaid
stateDiagram-v2
    [*] --> ouverte : trame hors limites<br/>ou 25 min sans trame
    ouverte --> ouverte : escalade à la garde (15 min)<br/>rappels toutes les 15 min
    ouverte --> acquittee : prise en charge<br/>(FC encore hors limites)
    ouverte --> close : prise en charge<br/>(FC déjà revenue)
    acquittee --> close : trame revenue dans les limites
    close --> [*]
```

## Alerte et escalade

```mermaid
sequenceDiagram
    participant H as Holter
    participant T as TTN + Node-RED
    participant A as API Vigie
    participant R as Médecin référent
    participant G as Garde
    H->>T: trame, état « FC basse »
    T->>A: POST /internal/ttn/uplink
    A->>A: alerte critique, escalade prévue à +15 min
    A->>R: mail sans donnée médicale
    Note over A: si le référent est absent<br/>ou si le mail échoue, la garde est prévenue tout de suite
    alt prise en charge avant 15 min
        R->>A: POST /alerts/{id}/ack (conduite tenue)
    else pas de réponse
        A->>G: mail d'escalade
        loop toutes les 15 min tant que l'alerte est ouverte
            A->>G: rappel
        end
    end
```

## Réglage envoyé au holter

```mermaid
sequenceDiagram
    participant M as Médecin
    participant A as API Vigie
    participant N as Node-RED + TTN
    participant H as Holter
    M->>A: PUT /patients/{id}/limits (45, 120)
    A->>A: version + 1, état « en attente »
    A->>N: downlink port 2
    Note over N: classe A : le message attend<br/>le prochain envoi du holter
    H->>N: trame montante (ancienne version)
    N->>H: downlink dans la fenêtre de réception
    H->>N: trame suivante (nouvelle version)
    N->>A: POST /internal/ttn/uplink
    A->>A: état « appliqué »
    Note over A: sans confirmation : nouvel envoi après 30 min,<br/>alerte « réglage non appliqué » après trois envois
```

## Modèle de données

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : ouvre
    USERS ||--o{ PATIENTS : "est référent de"
    HOLTERS ||--o| PATIENTS : "porté par"
    PATIENTS ||--o{ UPLINKS : reçoit
    HOLTERS ||--o{ UPLINKS : émet
    PATIENTS ||--o{ ALERTS : déclenche
    PATIENTS ||--o{ DOWNLINKS : "réglages de"
    PATIENTS ||--o{ TRANSFERS : "transféré par"
    USERS {
        int id
        string email
        string role
        string password_hash
        string totp_secret_enc
        bool available
        bool must_change_password
    }
    PATIENTS {
        int id
        string code
        int thr_low
        int thr_high
        int thr_version
        string thr_state
        int interval_min
        string rhythm_state
    }
    UPLINKS {
        int id
        datetime received_at
        int hr_mean
        int hr_min
        int hr_max
        string state
        float rssi
        float snr
    }
    ALERTS {
        int id
        string kind
        string severity
        string status
        datetime escalate_at
        string ack_outcome
    }
    AUDIT_LOG {
        int id
        datetime at
        string event
        string prev_hash
        string hash
    }
```

`audit_log` n'a volontairement aucune clé étrangère : une entrée doit rester lisible même si le compte ou le patient concerné est supprimé.

## Préoccupations transverses

- **Tâches périodiques.** `tick()` tourne toutes les 30 s, hors de la boucle asyncio. Avec PostgreSQL, un verrou consultatif garantit qu'une seule instance l'exécute.
- **Évolution du schéma.** Le prototype ajoute lui-même les colonnes facultatives qui manquent au démarrage. Une mise en service passerait par des migrations versionnées.
- **Temps réel.** Le site recharge les urgences toutes les 10 s. Un flux poussé par le serveur n'a pas été jugé nécessaire à ce rythme d'envoi (au mieux une trame toutes les 5 min par patient).
