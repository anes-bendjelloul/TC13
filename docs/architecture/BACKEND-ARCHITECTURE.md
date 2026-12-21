# TC-13 — Architecture backend

| Élément | Valeur |
|---|---|
| Statut | Référence ✅ ; points 🟡 à valider |
| Version | 3.0 (simplifiée) |
| Documents liés | [PRD](../../PRD.md) · [ERD](ERD.md) · [Contrat API](../API-CONTRACT.md) · [Décisions](../ARCHITECTURE-DECISIONS.md) · [Roadmap](../ROADMAP.md) |

Ce document est la **source de vérité** pour : la structure des dossiers, le rôle de chaque couche, la sécurité technique et les intégrations. Les tables sont dans l'[ERD](ERD.md) ; les endpoints dans le [contrat API](../API-CONTRACT.md) ; le « pourquoi » dans les [décisions](../ARCHITECTURE-DECISIONS.md).

---

## 1. L'architecture en bref

- **Une seule application FastAPI**, une seule base PostgreSQL : c'est un **monolithe**.
- Le code est rangé **par domaine métier** (`recruitment`, `interviews`…) : c'est un monolithe **modulaire**.
- Dans chaque domaine, on sépare **qui reçoit la requête** (router), **ce qu'on accepte et renvoie** (schemas), **les règles métier** (service) et **les tables** (models) : c'est une architecture **en couches inspirée de MVC**.

Stack : Python · FastAPI · PostgreSQL · SQLModel · Alembic · JWT · Argon2 · Pytest · Bruno.

Pas de microservices, pas de MongoDB, pas de Redis/Celery ([ADR-004](../ARCHITECTURE-DECISIONS.md#adr-004--monolithe-modulaire-plutôt-que-microservices)).

```mermaid
flowchart LR
    FE[Frontend] -->|HTTPS + JWT| APP
    AI[Assistant IA] -->|HTTPS + JWT de l'utilisateur| APP
    APP[Application FastAPI unique] --> DB[(PostgreSQL)]
    APP --> ST[[Stockage privé des documents]]
    APP --> EM[[Fournisseur email]]
```

---

## 2. Les couches d'un module

| Fichier | Rôle | Ne doit PAS |
|---|---|---|
| `router.py` | Déclarer les routes, lire les paramètres, appeler le service, renvoyer le bon schéma et le bon code HTTP | Contenir des règles métier ou des requêtes SQL |
| `schemas.py` | Décrire les données acceptées (`XxxCreate`, `XxxUpdate`) et renvoyées (`XxxRead`) | Exposer `password_hash`, `token_hash`, `storage_key` |
| `service.py` | Appliquer les règles métier, les transitions de statut, les permissions sur la ressource ; gérer la transaction ; écrire l'audit | Dépendre des objets HTTP (`Request`, `Response`) |
| `models.py` | Déclarer les tables SQLModel (`table=True`) et leurs contraintes | Contenir de la logique métier |

Analogie MVC : le **router** est le contrôleur, les **schemas** sont la vue (ce que voit le client), **service + models** forment le modèle.

Un fichier n'est créé que **quand on en a besoin**. Pas de `repository.py` sauf si des requêtes complexes le justifient (ex. calcul des créneaux) — à discuter le moment venu. Pas de dossiers globaux `models/`, `schemas/` ou `services/`.

### Flux d'une requête

```mermaid
sequenceDiagram
    participant C as Client
    participant R as router.py
    participant D as Dépendances FastAPI
    participant S as service.py
    participant DB as PostgreSQL
    C->>R: POST /api/v1/recruitment-requests/{id}/submit
    R->>D: utilisateur courant + session DB
    D-->>R: utilisateur authentifié, session
    R->>S: submit_request(session, user, id, data)
    S->>DB: charger la demande (verrouillée)
    S->>S: vérifier propriétaire, statut, champs requis
    S->>DB: mettre à jour le statut + écrire l'audit
    S-->>R: demande mise à jour
    R-->>C: 200 + RecruitmentRequestRead
```

---

## 3. Modules métier

| Module | Responsabilité | Tables ([ERD §3](ERD.md#3-tables-par-module-backend)) |
|---|---|---|
| `auth` | Connexion (`/auth/login`), vérification du JWT, utilisateur courant (`/auth/me`) | — |
| `users` | Comptes internes et rôles | `USERS`, `ROLES`, `USER_ROLES` |
| `recruitment` | Demandes de recrutement, lieux et postes, revues DRH, compétences | `RECRUITMENT_REQUESTS`, `RECRUITMENT_REQUEST_LOCATIONS`, `REQUEST_REVIEWS`, `RECRUITMENT_REQUEST_SKILLS`, `SKILLS` |
| `job_postings` | Offres, versions de fiche de poste, exigences, stratégies | `JOB_POSTINGS`, `JOB_POSTING_VERSIONS`, `JOB_REQUIREMENTS`, `SEARCH_STRATEGIES`, `SEARCH_STRATEGY_CHANNELS` |
| `candidates` | Profils candidats, invitations, **acceptation d'invitation et création du compte candidat**, espace candidat | `CANDIDATES`, `CANDIDATE_INVITATIONS` |
| `applications` | Candidatures et présélection | `APPLICATIONS` |
| `documents` | Métadonnées, upload et téléchargement des documents | `DOCUMENTS` |
| `interviews` | Disponibilités, entretiens, créneaux, demandes de report | `AVAILABILITY_SLOTS`, `INTERVIEWS`, `INTERVIEW_EVALUATORS`, `INTERVIEW_SLOTS`, `INTERVIEW_TIME_REQUESTS`, `INTERVIEW_PREFERRED_SLOTS` |
| `evaluations` | Grilles (préparées par le manager), évaluations, notes, synthèse | `EVALUATION_CRITERIA`, `EVALUATIONS`, `EVALUATION_SCORES` |
| `decisions` | Décisions, candidats retenus, approbations | `DECISIONS`, `DECISION_SELECTIONS`, `DECISION_APPROVALS` |
| `notifications` | Notifications in-app, historique des emails | `NOTIFICATIONS`, `EMAIL_LOGS` |
| `audit` 🟡 | Journal des actions (à créer en Phase 4, voir [ADR-017](../ARCHITECTURE-DECISIONS.md#adr-017--arborescence-backend-simplifiée)) | `AUDIT_LOGS` |

### 3.1 `auth` ou `candidates` : qui fait quoi ?

| Besoin | Module responsable | Détail |
|---|---|---|
| Se connecter (email + mot de passe) | `auth` | Vérifie le mot de passe, émet le JWT |
| Lire le JWT d'une requête, connaître l'utilisateur courant | `auth` + `core/permissions.py` | Dépendance `get_current_user` |
| Créer et révoquer une invitation | `candidates` | Recruteur |
| Vérifier un token d'invitation, l'accepter, créer le compte `CANDIDATE`, le relier au profil | `candidates` | Toute l'opération dans une seule transaction (ERD §8) |
| Créer la ligne `USERS` et attribuer le rôle | `users` (appelé par `candidates`) | Fonction de service sans commit |
| Hacher le mot de passe, émettre le JWT après activation | `core/security.py` (utilisé par `candidates`) | Pas de dépendance vers le module `auth` |

Règle simple : **`auth` sait qui vous êtes ; `candidates` sait comment un candidat devient utilisateur.**

---

## 4. Règles de dépendance entre modules

1. Un module utilise le **service** d'un autre module ; il ne modifie jamais directement les tables d'un autre module.
2. `audit` et `notifications` sont **appelés** par les autres modules ; ils n'appellent pas les modules métier.
3. `core/` et `db/` ne dépendent d'aucun module métier.
4. Pas d'import circulaire. Le sens des dépendances suit le processus :

```mermaid
flowchart TD
    DEC[decisions] --> EVA[evaluations]
    DEC --> APP[applications]
    EVA --> INT[interviews]
    INT --> APP
    APP --> CAN[candidates]
    APP --> JOB[job_postings]
    DOC[documents] --> CAN
    JOB --> REC[recruitment]
    REC --> USR[users]
    CAN --> USR
    AUTH[auth] --> USR
```

---

## 5. Structure des dossiers

### 5.1 État actuel du dépôt (Phase 0)

Seuls des dossiers vides existent (fichiers `__init__.py` vides et `.gitkeep`) ; **aucun code**.

```text
backend/
├── app/
│   ├── __init__.py
│   ├── api/
│   │   └── v1/
│   ├── core/
│   ├── db/
│   └── modules/
│       ├── auth/
│       ├── users/
│       ├── recruitment/
│       ├── job_postings/
│       ├── candidates/
│       ├── applications/
│       ├── documents/
│       ├── interviews/
│       ├── evaluations/
│       ├── decisions/
│       └── notifications/
├── alembic/
│   └── versions/
├── tests/
│   ├── unit/
│   └── integration/
└── bruno/
```

### 5.2 Cible et phase de création des fichiers

```text
backend/
├── app/
│   ├── main.py                 # Phase 1 — crée l'app FastAPI, CORS, monte le router v1
│   ├── api/v1/router.py        # Phase 1 — regroupe les routers des modules sous /api/v1
│   ├── core/
│   │   ├── config.py           # Phase 2 — paramètres lus depuis .env
│   │   ├── security.py         # Phase 3 — hash Argon2, création/lecture des JWT
│   │   ├── permissions.py      # Phase 3 — dépendances get_current_user, require_roles
│   │   └── exceptions.py       # Phase 3 🟡 — erreurs métier et format d'erreur commun
│   ├── db/
│   │   ├── session.py          # Phase 2 — connexion et session par requête
│   │   └── base.py             # Phase 2 — importe tous les modèles pour Alembic
│   ├── integrations/           # Phase 5 🟡 — créé seulement à ce moment
│   │   ├── email/              # envoi d'emails (séparé de la logique de notification)
│   │   └── storage/            # stockage privé des fichiers
│   └── modules/<module>/       # Phases 3 à 7 — models.py, schemas.py, router.py, service.py
├── alembic/versions/           # Phase 2 — migrations
├── alembic.ini                 # Phase 2
├── tests/
│   ├── conftest.py             # Phase 1 — client de test, puis base de test (Phase 2)
│   ├── unit/                   # règles métier testées sans HTTP (ex. calcul des créneaux)
│   └── integration/            # appels HTTP réels sur une base de test
├── bruno/                      # collections de requêtes manuelles, sans secrets
├── requirements.txt            # Phase 1 — dépendances, versions épinglées
├── .env.example                # Phase 2 — variables, sans valeurs réelles
└── README.md                   # Phase 1 — comment lancer le projet
```

Les éléments marqués 🟡 ne figurent pas dans l'arborescence de référence minimale ; ils sont proposés pour la phase indiquée ([ADR-017](../ARCHITECTURE-DECISIONS.md#adr-017--arborescence-backend-simplifiée)).

---

## 6. Base de données

- **Modèles** : classes SQLModel avec `table=True`, une par table de l'ERD, dans le `models.py` du module. Les contraintes (`UNIQUE`, `CHECK`, index partiels) sont déclarées dans `__table_args__`.
- **Schémas d'API** : classes séparées des modèles ; on ne renvoie jamais un modèle de table directement.
- **Statuts** : `StrEnum` Python identiques à l'[ERD §6](ERD.md#6-statuts-et-transitions).
- **Session** : `db/session.py` crée un seul moteur ; `get_session()` ouvre une session par requête (dépendance FastAPI).
- **Transaction** : voir §6.1.
- **Migrations** : Alembic uniquement ; chaque migration autogénérée est **relue** (Alembic ne voit pas tout, par exemple certains `CHECK` et index partiels). Jamais de `create_all()` hors des tests.
- **Tests** : base dédiée `tc13_test`, jamais la base de développement.

### 6.1 Frontière de transaction

Une **transaction** regroupe plusieurs écritures en base qui réussissent ou échouent **ensemble**.

1. **Une opération métier complète = une seule transaction.** Exemple : confirmer un créneau = mettre à jour le créneau, les autres créneaux, l'entretien, écrire l'audit et les notifications.
2. **Le service de premier niveau possède la transaction** : c'est la fonction de service appelée par le router. Elle seule appelle `session.commit()` à la fin, ou `session.rollback()` en cas d'erreur.
3. **Les fonctions de service secondaires** (y compris celles d'autres modules : `audit`, `notifications`, `users`…) reçoivent la même `session`, ajoutent leurs changements (`session.add`, éventuellement `session.flush()` pour obtenir un identifiant) et **ne font jamais `commit()` ni `rollback()`**.
4. Les effets externes (email) se font **après** le commit, jamais au milieu de la transaction.

```mermaid
sequenceDiagram
    participant R as router.py
    participant S as service principal
    participant A as audit.service
    participant N as notifications.service
    participant DB as PostgreSQL
    R->>S: select_slot(session, user, interview_id, slot_id)
    S->>DB: verrous et mises à jour
    S->>A: record(session, ...) sans commit
    S->>N: create(session, ...) sans commit
    S->>DB: commit (tout ou rien)
    S-->>R: entretien confirmé
```

---

## 7. Configuration (`core/config.py`)

Paramètres lus depuis les variables d'environnement / `.env` (pydantic-settings). Les noms ci-dessous sont proposés 🟡 ; les valeurs réelles ne sont **jamais** commitées.

| Variable | Rôle |
|---|---|
| `APP_ENV` | `development`, `test` ou `production` |
| `DATABASE_URL` | Connexion PostgreSQL de développement |
| `TEST_DATABASE_URL` | Connexion PostgreSQL de test |
| `SECRET_KEY` | Signature des JWT |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Durée de validité du JWT (❓ A3) |
| `CORS_ORIGINS` | Adresses du Frontend autorisées |
| `INVITATION_EXPIRE_HOURS` | Validité d'une invitation (❓ Q6) |
| `FRONTEND_ACTIVATION_URL` | Page Frontend vers laquelle pointe le lien d'invitation (❓ A5) |
| `EMAIL_BACKEND` | `console` (développement) ou fournisseur réel |
| `STORAGE_LOCAL_PATH` | Dossier local des documents (déjà ignoré par Git : `storage/`) |

---

## 8. Authentification et autorisation

On utilise des **dépendances FastAPI** (`Depends`), **pas** de middleware maison pour l'authentification ou les permissions.

```mermaid
flowchart LR
    A[Requête + Bearer JWT] --> B{Token valide ?}
    B -- non --> E401[401]
    B -- oui --> C[Charger l'utilisateur actif et ses rôles]
    C --> D{Rôle autorisé ?}
    D -- non --> E403[403]
    D -- oui --> F{Lien avec la ressource ?}
    F -- non --> E404[404]
    F -- oui --> G[Le service exécute l'action]
```

1. **Authentification** — `POST /auth/login` vérifie le mot de passe (Argon2) et renvoie un JWT. La dépendance `get_current_user` lit le token, vérifie sa date d'expiration, charge l'utilisateur et vérifie qu'il est actif.
2. **Rôle (RBAC)** — la dépendance `require_roles(...)` protège les routes réservées (ex. seule la DRH approuve).
3. **Ressource** — le service vérifie le lien entre l'utilisateur et la ressource (ex. un évaluateur n'accède qu'aux entretiens où il est affecté). Une ressource inaccessible renvoie **404**, pour ne pas révéler son existence (❓ A4).

Les rôles sont relus en base à chaque requête : un retrait de rôle s'applique immédiatement. Matrice complète : [contrat API §4](../API-CONTRACT.md#4-rôles-et-permissions).

---

## 9. Intégrations

Créées **en Phase 5**, quand elles deviennent nécessaires.

### 9.1 Email — `app/integrations/email/`

- Une classe `EmailSender` avec une méthode `send(...)`. Implémentation `ConsoleEmailSender` (affiche l'email dans la console) pour le développement et les tests ; fournisseur réel choisi plus tard 🟡.
- **Séparation** : le module `notifications` décide **quoi** envoyer et à **qui** (logique métier) et écrit `EMAIL_LOGS` ; `integrations/email` sait seulement **comment** envoyer.
- **Au MVP, un seul email** : l'invitation initiale du candidat. Les propositions de créneaux, confirmations et reports d'entretien sont signalés par **notifications in-app**. Les rappels automatiques sont reportés.
- L'envoi a lieu **après** le commit (`BackgroundTasks` de FastAPI). Un échec est consigné dans `EMAIL_LOGS` sans annuler l'action métier.

### 9.2 Stockage des documents — `app/integrations/storage/`

- Une classe `StorageBackend` (`save`, `open`, `delete`). Implémentation locale (dossier `storage/`) au départ ; stockage objet plus tard 🟡.
- La base ne garde que les métadonnées et la `storage_key` ([ADR-010](../ARCHITECTURE-DECISIONS.md#adr-010--stockage-des-documents-hors-postgresql)).
- Téléchargement uniquement par `GET /documents/{id}/download`, après contrôle d'accès.

### 9.3 Assistant IA

L'IA appelle l'API comme le Frontend, avec le JWT de l'utilisateur ; aucun accès direct à la base ni au stockage ([ADR-013](../ARCHITECTURE-DECISIONS.md#adr-013--lassistant-ia-passe-par-lapi-backend)).

---

## 10. Gestion des erreurs

- `core/exceptions.py` (Phase 3) définit quelques erreurs métier : ressource introuvable, action interdite, conflit (transition impossible, doublon, créneau pris), règle métier violée. Chacune porte un **code stable**.
- Des gestionnaires d'exceptions FastAPI les convertissent au format commun défini dans le [contrat API §6](../API-CONTRACT.md#6-format-des-erreurs), y compris les erreurs de validation (422).
- Une erreur inattendue renvoie `500 INTERNAL_ERROR` sans détail technique ; la trace complète va dans les logs du serveur.

---

## 11. Sécurité

- Mots de passe hachés avec Argon2id ; jamais stockés ni journalisés en clair.
- JWT de courte durée, `SECRET_KEY` forte dans `.env`, algorithme fixé côté serveur.
- Contrôle du rôle **et** de la ressource sur chaque endpoint, couvert par des tests « accès refusé ».
- Candidat : uniquement ses candidatures, entretiens et créneaux. Évaluateur : uniquement ses entretiens.
- Invitations : token aléatoire, stocké haché, expirant, révocable, à usage unique.
- Documents : jamais publics ; type et taille contrôlés ; le nom du fichier n'est jamais utilisé comme chemin.
- Aucun secret, mot de passe, token brut ni contenu de CV dans les logs, l'audit ou Git.
- CORS limité aux adresses du Frontend ; HTTPS hors développement.
- Requêtes SQL uniquement via l'ORM ou des paramètres liés (pas de concaténation de chaînes).

---

## 12. Exclu au démarrage

MongoDB, Redis, Celery, microservices, middleware d'authentification maison, couche repository systématique, synchronisation de calendriers externes. À réévaluer seulement si un besoin réel et mesuré apparaît.
