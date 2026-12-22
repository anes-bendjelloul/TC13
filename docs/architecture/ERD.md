# TC-13 — DOXA : modèle relationnel (ERD)

| Élément | Valeur |
|---|---|
| Statut | **Proposé** — à valider par Backend, Frontend et IA avant la première migration métier |
| Version | V6.1, revue finale de la Phase 0 intégrée (voir §1.3) |
| Base | PostgreSQL + SQLModel |
| Identifiants | `UUID` générés par l'application |
| Dates/heures | `TIMESTAMPTZ`, stockées en UTC |
| Documents liés | [PRD](../../PRD.md) · [Architecture backend](BACKEND-ARCHITECTURE.md) · [Contrat API](../API-CONTRACT.md) · [Décisions](../ARCHITECTURE-DECISIONS.md) · [Roadmap](../ROADMAP.md) |

Ce document est la **source de vérité** pour : les tables, les colonnes, les relations, les contraintes, les **statuts** et les **règles d'intégrité**. Les autres documents y renvoient.

> Les tables sont créées **par lots**, phase par phase (voir [roadmap](../ROADMAP.md)), jamais toutes en une seule migration.

Légende : ✅ confirmé · 🟡 proposé · ❓ question ouverte (§9).

---

## 1. Historique des versions du modèle

### 1.1 V5 → V6 (2026-12-21)

L'ancien fichier `ERD-V5.md` a été supprimé ; les changements apportés sont conservés ici.

| # | Changement | Raison |
|---|---|---|
| C1 | `RECRUITMENT_REQUEST_REVIEWS` → `REQUEST_REVIEWS`, avec `author_id` et l'action `clarification_answered` | Conserver les **échanges** de clarification (question DRH + réponse manager) |
| C2 | Nouvelle table `RECRUITMENT_REQUEST_SKILLS` | Le manager indique les compétences attendues dès la demande |
| C3 | `RESCHEDULE_REQUESTS` / `RESCHEDULE_PREFERRED_SLOTS` → `INTERVIEW_TIME_REQUESTS` / `INTERVIEW_PREFERRED_SLOTS`, avec `request_type` | Une table pour « aucun créneau ne convient » **et** « report d'un entretien confirmé » |
| C4 | Nouvelle table `DECISION_SELECTIONS` ; suppression de `decisions.application_id` | Une demande peut porter sur plusieurs postes : une décision peut retenir plusieurs candidats |
| C5 | `DOCUMENTS.candidate_id` obligatoire, `application_id` facultatif | Un CV appartient au candidat et peut servir à plusieurs candidatures |
| C6 | `JOB_POSTING_VERSIONS` : `status`, `validated_by`, `validated_at` | La DRH valide le profil (étape 3) |
| C7 | `INTERVIEWS` : fenêtre de recherche et `mode` | Le coordinateur choisit la période recherchée |
| C8 | `EVALUATIONS.status` (`draft`/`submitted`) | Brouillon avant soumission |
| C9 | `DECISIONS.summary` et statut `draft` | Le recruteur rédige la synthèse avant de soumettre |
| C10 | `APPLICATIONS.status` : `hired`/`closed` → `selected`/`not_selected` | La signature du contrat est hors périmètre |
| C11 | `AUDIT_LOGS.source` | Distinguer actions du Frontend, de l'assistant IA et du système |
| C12 | `JOB_POSTINGS.recruitment_request_id` unique (1–0..1) | Une demande approuvée produit une offre (❓ Q3) |

### 1.2 V6 → V6.1 : simplifications (2026-12-21)

Objectif : retirer la complexité **technique** inutile pour des développeurs qui apprennent, **sans retirer de fonctionnalité métier**.

| # | Simplification | Ce qui garantit toujours la règle |
|---|---|---|
| S1 | Suppression des **FK composites** (applications → versions, evaluations → interview_evaluators, decision_selections → applications/decisions) et de la colonne technique `decision_selections.job_posting_id` | Règles R3, R6, R8 appliquées par les services et **testées** (§7.3) |
| S2 | Suppression des colonnes non nécessaires au MVP : `users.last_login_at`, `user_roles.assigned_by`, `documents.checksum_sha256`, `interviews.round_number`, `evaluation_criteria.display_order`, `audit_logs.request_id` | Aucune règle métier ne les utilisait |
| S3 | Verrouillage de la sélection de créneau : `SELECT … FOR UPDATE` sur les lignes `USERS` des évaluateurs (au lieu de verrous consultatifs) ; abandon de la contrainte d'exclusion optionnelle | Index unique partiel + transaction (§8) |
| S4 | Valeurs non validées (durées, échelle de notation, nombre de créneaux, listes de canaux) retirées des contraintes et déplacées en questions ouvertes | §9 |
| S5 | `SKILLS` rattachée au module `recruitment` (premier usage : étape 1) | Évite une dépendance circulaire entre modules |

Aucune entité n'a été supprimée.

### 1.3 Revue finale de la Phase 0 (2026-12-21)

Améliorations validées par le binôme Backend, intégrées sans créer de nouvelle version du modèle.

| # | Changement | Raison |
|---|---|---|
| F1 | Nouvelle table `RECRUITMENT_REQUEST_LOCATIONS` (lieu + nombre de postes) ; `location` et `positions_count` retirés de `RECRUITMENT_REQUESTS` ; le total des postes est **calculé** | Une demande peut porter sur plusieurs lieux (ex. Oran : 2 postes, Tlemcen : 1 poste) ; un total calculé ne peut pas contredire le détail |
| F2 | `JOB_POSTING_VERSIONS.location` retirée ; les lieux d'une offre sont ceux de sa demande | Modèle le plus simple : une seule liste de lieux, au même endroit (❓ Q27) |
| F3 | Index unique partiel : une seule version `approved` par offre ; politique de nouvelle version après réception de candidatures (R14) | Chaque candidature garde la version sur laquelle elle a été évaluée |
| F4 | Les conflits d'entretien sont vérifiés pour le **candidat** et pour **chaque évaluateur affecté** (R5) ; ordre de verrouillage déterministe incluant le candidat (§8.1) | Un candidat ne peut pas avoir deux entretiens confirmés au même moment |
| F5 | `approval_round` sur `DECISIONS` et `DECISION_APPROVALS` | Exactement une approbation DRH et une approbation manager **par tour** ; une décision révisée repasse par les deux approbations, et l'historique des tours précédents est conservé |
| F6 | `DECISION_SELECTIONS.selection_type` et `rank` retirés | Pas de suppléants au MVP (❓ Q13) ; chaque ligne = un candidat retenu |
| F7 | La grille d'évaluation est préparée par le **manager** auteur de la demande (R13) | Responsabilité métier confirmée |
| F8 | L'acceptation d'invitation appartient au module `candidates` ; `auth` gère seulement la connexion et les JWT | Responsabilités claires entre modules |
| F9 | `EMAIL_LOGS.email_type` : seul `candidate_invitation` au MVP | Les propositions, confirmations et reports d'entretien passent par les notifications in-app |

---

## 2. Diagramme

Le diagramme montre les clés et les colonnes principales ; le détail est au §4.

```mermaid
erDiagram
    USERS {
        uuid id PK
        varchar email UK
        varchar password_hash
        varchar first_name
        varchar last_name
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    ROLES {
        uuid id PK
        varchar code UK
        varchar name
    }
    USER_ROLES {
        uuid user_id PK, FK
        uuid role_id PK, FK
        timestamptz assigned_at
    }
    RECRUITMENT_REQUESTS {
        uuid id PK
        uuid manager_id FK
        varchar title
        varchar department
        text reason
        text missions
        varchar status
        timestamptz submitted_at
        timestamptz decided_at
        timestamptz created_at
        timestamptz updated_at
    }
    REQUEST_REVIEWS {
        uuid id PK
        uuid request_id FK
        uuid author_id FK
        varchar action
        text comment
        timestamptz created_at
    }
    RECRUITMENT_REQUEST_LOCATIONS {
        uuid id PK
        uuid request_id FK
        varchar location
        integer positions_count
    }
    SKILLS {
        uuid id PK
        varchar name UK
        varchar category
    }
    RECRUITMENT_REQUEST_SKILLS {
        uuid request_id PK, FK
        uuid skill_id PK, FK
        varchar requirement_level
        text notes
    }
    JOB_POSTINGS {
        uuid id PK
        uuid recruitment_request_id FK, UK
        uuid created_by FK
        varchar status
        timestamptz created_at
        timestamptz updated_at
    }
    JOB_POSTING_VERSIONS {
        uuid id PK
        uuid job_posting_id FK
        integer version_number
        varchar title
        text description
        text responsibilities
        varchar status
        uuid created_by FK
        uuid validated_by FK
        timestamptz validated_at
        timestamptz created_at
    }
    JOB_REQUIREMENTS {
        uuid id PK
        uuid job_posting_version_id FK
        uuid skill_id FK
        varchar requirement_type
        text description
    }
    SEARCH_STRATEGIES {
        uuid id PK
        uuid job_posting_id FK
        uuid proposed_by FK
        uuid validated_by FK
        varchar status
        text notes
        text review_comment
        timestamptz proposed_at
        timestamptz validated_at
        timestamptz created_at
    }
    SEARCH_STRATEGY_CHANNELS {
        uuid id PK
        uuid strategy_id FK
        varchar channel_type
        text details
    }
    CANDIDATES {
        uuid id PK
        uuid user_id FK, UK
        varchar first_name
        varchar last_name
        varchar email UK
        varchar phone_number
        timestamptz created_at
        timestamptz updated_at
    }
    CANDIDATE_INVITATIONS {
        uuid id PK
        uuid candidate_id FK
        uuid triggering_application_id FK
        uuid invited_by FK
        varchar token_hash UK
        timestamptz expires_at
        timestamptz used_at
        timestamptz revoked_at
        timestamptz created_at
    }
    APPLICATIONS {
        uuid id PK
        uuid candidate_id FK
        uuid job_posting_id FK
        uuid job_posting_version_id FK
        varchar status
        text screening_reason
        uuid screened_by FK
        timestamptz screened_at
        timestamptz applied_at
        timestamptz created_at
        timestamptz updated_at
    }
    DOCUMENTS {
        uuid id PK
        uuid candidate_id FK
        uuid application_id FK
        uuid uploaded_by FK
        varchar document_type
        varchar file_name
        varchar mime_type
        bigint size_bytes
        text storage_key UK
        timestamptz created_at
    }
    AVAILABILITY_SLOTS {
        uuid id PK
        uuid evaluator_id FK
        timestamptz starts_at
        timestamptz ends_at
        varchar status
        timestamptz created_at
    }
    INTERVIEWS {
        uuid id PK
        uuid application_id FK
        uuid created_by FK
        varchar interview_type
        integer duration_minutes
        varchar mode
        varchar location
        timestamptz search_window_starts_at
        timestamptz search_window_ends_at
        varchar status
        text notes
        timestamptz created_at
        timestamptz updated_at
    }
    INTERVIEW_EVALUATORS {
        uuid interview_id PK, FK
        uuid evaluator_id PK, FK
        uuid assigned_by FK
        timestamptz assigned_at
    }
    INTERVIEW_SLOTS {
        uuid id PK
        uuid interview_id FK
        uuid time_request_id FK
        timestamptz starts_at
        timestamptz ends_at
        varchar status
        timestamptz expires_at
        uuid selected_by FK
        timestamptz selected_at
        timestamptz created_at
    }
    INTERVIEW_TIME_REQUESTS {
        uuid id PK
        uuid interview_id FK
        uuid requested_by FK
        varchar request_type
        text reason
        varchar status
        uuid handled_by FK
        timestamptz created_at
        timestamptz resolved_at
    }
    INTERVIEW_PREFERRED_SLOTS {
        uuid id PK
        uuid time_request_id FK
        timestamptz starts_at
        timestamptz ends_at
    }
    EVALUATION_CRITERIA {
        uuid id PK
        uuid job_posting_version_id FK
        uuid created_by FK
        varchar name
        text description
        numeric weight
        numeric max_score
    }
    EVALUATIONS {
        uuid id PK
        uuid interview_id FK
        uuid evaluator_id FK
        varchar status
        varchar recommendation
        text comments
        timestamptz submitted_at
        timestamptz created_at
        timestamptz updated_at
    }
    EVALUATION_SCORES {
        uuid id PK
        uuid evaluation_id FK
        uuid criterion_id FK
        numeric score
        text comment
    }
    DECISIONS {
        uuid id PK
        uuid job_posting_id FK
        uuid proposed_by FK
        varchar outcome
        varchar status
        integer approval_round
        text summary
        text reason
        timestamptz submitted_at
        timestamptz finalized_at
        timestamptz created_at
    }
    DECISION_SELECTIONS {
        uuid id PK
        uuid decision_id FK
        uuid application_id FK
        text comment
    }
    DECISION_APPROVALS {
        uuid id PK
        uuid decision_id FK
        uuid required_role_id FK
        integer approval_round
        uuid approver_id FK
        varchar status
        text comment
        timestamptz decided_at
    }
    NOTIFICATIONS {
        uuid id PK
        uuid recipient_id FK
        varchar event_type
        varchar title
        text message
        varchar related_entity_type
        uuid related_entity_id
        timestamptz read_at
        timestamptz created_at
    }
    EMAIL_LOGS {
        uuid id PK
        uuid notification_id FK
        uuid invitation_id FK
        varchar recipient_email
        varchar email_type
        varchar status
        integer attempt_number
        varchar provider_message_id
        text error_message
        timestamptz sent_at
        timestamptz created_at
    }
    AUDIT_LOGS {
        uuid id PK
        uuid actor_user_id FK
        varchar actor_type
        varchar source
        varchar action
        varchar entity_type
        uuid entity_id
        jsonb details
        timestamptz created_at
    }

    USERS ||--o{ USER_ROLES : has
    ROLES ||--o{ USER_ROLES : granted_through

    USERS ||--o{ RECRUITMENT_REQUESTS : submits
    RECRUITMENT_REQUESTS ||--|{ RECRUITMENT_REQUEST_LOCATIONS : located_in
    RECRUITMENT_REQUESTS ||--o{ REQUEST_REVIEWS : history
    USERS ||--o{ REQUEST_REVIEWS : writes
    RECRUITMENT_REQUESTS ||--o{ RECRUITMENT_REQUEST_SKILLS : expects
    SKILLS ||--o{ RECRUITMENT_REQUEST_SKILLS : referenced_by

    RECRUITMENT_REQUESTS ||--o| JOB_POSTINGS : produces
    USERS ||--o{ JOB_POSTINGS : creates
    JOB_POSTINGS ||--|{ JOB_POSTING_VERSIONS : versioned_as
    USERS ||--o{ JOB_POSTING_VERSIONS : authors
    JOB_POSTING_VERSIONS ||--o{ JOB_REQUIREMENTS : defines
    SKILLS ||--o{ JOB_REQUIREMENTS : referenced_by
    JOB_POSTINGS ||--o{ SEARCH_STRATEGIES : sourced_by
    USERS ||--o{ SEARCH_STRATEGIES : proposes
    SEARCH_STRATEGIES ||--|{ SEARCH_STRATEGY_CHANNELS : uses

    USERS |o--o| CANDIDATES : candidate_account
    CANDIDATES ||--o{ CANDIDATE_INVITATIONS : receives
    USERS ||--o{ CANDIDATE_INVITATIONS : sends
    APPLICATIONS |o--o{ CANDIDATE_INVITATIONS : triggers
    CANDIDATES ||--o{ APPLICATIONS : applies
    JOB_POSTINGS ||--o{ APPLICATIONS : receives
    JOB_POSTING_VERSIONS ||--o{ APPLICATIONS : assessed_against
    CANDIDATES ||--o{ DOCUMENTS : owns
    APPLICATIONS |o--o{ DOCUMENTS : attached_to
    USERS |o--o{ DOCUMENTS : uploads

    USERS ||--o{ AVAILABILITY_SLOTS : declares
    APPLICATIONS ||--o{ INTERVIEWS : has
    USERS ||--o{ INTERVIEWS : coordinates
    INTERVIEWS ||--|{ INTERVIEW_EVALUATORS : assigns
    USERS ||--o{ INTERVIEW_EVALUATORS : participates
    INTERVIEWS ||--o{ INTERVIEW_SLOTS : proposes
    INTERVIEWS ||--o{ INTERVIEW_TIME_REQUESTS : receives
    USERS ||--o{ INTERVIEW_TIME_REQUESTS : requests
    INTERVIEW_TIME_REQUESTS ||--|{ INTERVIEW_PREFERRED_SLOTS : suggests
    INTERVIEW_TIME_REQUESTS |o--o{ INTERVIEW_SLOTS : answered_by

    JOB_POSTING_VERSIONS ||--o{ EVALUATION_CRITERIA : defines
    INTERVIEWS ||--o{ EVALUATIONS : receives
    USERS ||--o{ EVALUATIONS : writes
    EVALUATIONS ||--o{ EVALUATION_SCORES : contains
    EVALUATION_CRITERIA ||--o{ EVALUATION_SCORES : scored_in

    JOB_POSTINGS ||--o{ DECISIONS : concludes
    USERS ||--o{ DECISIONS : proposes
    DECISIONS ||--o{ DECISION_SELECTIONS : selects
    APPLICATIONS ||--o{ DECISION_SELECTIONS : selected_in
    DECISIONS ||--|{ DECISION_APPROVALS : requires
    ROLES ||--o{ DECISION_APPROVALS : required_role
    USERS |o--o{ DECISION_APPROVALS : approves

    USERS ||--o{ NOTIFICATIONS : receives
    NOTIFICATIONS |o--o{ EMAIL_LOGS : delivered_by
    CANDIDATE_INVITATIONS |o--o{ EMAIL_LOGS : delivered_by
    USERS |o--o{ AUDIT_LOGS : performs
```

---

## 3. Tables par module backend

Les noms de modules sont ceux de `backend/app/modules/` (voir [architecture](BACKEND-ARCHITECTURE.md#5-structure-des-dossiers)).

| Module | Tables | Étapes PRD |
|---|---|---|
| `users` | `USERS`, `ROLES`, `USER_ROLES` | Transverse |
| `auth` | — (utilise `users`) | Transverse |
| `recruitment` | `RECRUITMENT_REQUESTS`, `RECRUITMENT_REQUEST_LOCATIONS`, `REQUEST_REVIEWS`, `RECRUITMENT_REQUEST_SKILLS`, `SKILLS` | 1, 2 |
| `job_postings` | `JOB_POSTINGS`, `JOB_POSTING_VERSIONS`, `JOB_REQUIREMENTS`, `SEARCH_STRATEGIES`, `SEARCH_STRATEGY_CHANNELS` | 3, 4 |
| `candidates` | `CANDIDATES`, `CANDIDATE_INVITATIONS` | 6 (invitation et activation du compte) |
| `applications` | `APPLICATIONS` | 5, 6 |
| `documents` | `DOCUMENTS` | 5 |
| `interviews` | `AVAILABILITY_SLOTS`, `INTERVIEWS`, `INTERVIEW_EVALUATORS`, `INTERVIEW_SLOTS`, `INTERVIEW_TIME_REQUESTS`, `INTERVIEW_PREFERRED_SLOTS` | 7 |
| `evaluations` | `EVALUATION_CRITERIA`, `EVALUATIONS`, `EVALUATION_SCORES` | 8 |
| `decisions` | `DECISIONS`, `DECISION_SELECTIONS`, `DECISION_APPROVALS` | 9 |
| `notifications` | `NOTIFICATIONS`, `EMAIL_LOGS` | Transverse |
| `audit` 🟡 (créé en Phase 4) | `AUDIT_LOGS` | Transverse |

> Le module `audit` ne figure pas dans l'arborescence de référence actuelle ; son ajout en Phase 4 est proposé dans l'[ADR-017](../ARCHITECTURE-DECISIONS.md#adr-017--arborescence-backend-simplifiée).

---

## 4. Dictionnaire des tables

Conventions communes :

- `id UUID PK` partout, sauf tables d'association à clé primaire composée de deux colonnes.
- `created_at TIMESTAMPTZ NOT NULL` ; `updated_at` sur les tables modifiables.
- Statuts : `VARCHAR` + contrainte `CHECK` sur les valeurs du §6, et `StrEnum` Python identique.
- **NN** = NOT NULL, **N** = nullable.

### 4.1 Identité — module `users`

**USERS** — tout compte pouvant se connecter (personnel interne et candidats ayant activé leur compte).

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| email | varchar(255) | NN | Unique, stocké en minuscules |
| password_hash | varchar(255) | NN | Hash Argon2 ; jamais renvoyé par l'API |
| first_name, last_name | varchar(100) | NN | |
| is_active | boolean | NN | Défaut `true` ; on désactive au lieu de supprimer |
| created_at, updated_at | timestamptz | NN | |

**ROLES** — référentiel chargé par une migration de données.

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| code | varchar(50) | NN | Unique : `MANAGER`, `HR`, `RECRUITER`, `EVALUATION_COORDINATOR`, `EVALUATOR`, `CANDIDATE` ✅ (rôle d'administration : ❓ Q1) |
| name | varchar(100) | NN | Libellé affiché |

**USER_ROLES** — association N–N ; PK `(user_id, role_id)` ; `assigned_at` NN.

> ⚠️ **Remplacé le 2026-12-22 ([ADR-018](../ARCHITECTURE-DECISIONS.md#adr-018--un-seul-rôle-par-utilisateur))** : un utilisateur a **un seul rôle**, stocké dans `USERS.role` (contrainte `CHECK`). `ROLES` et `USER_ROLES` ne sont pas créées. Le diagramme ci-dessus sera mis à jour avec le coéquipier BD.

### 4.2 Demandes — module `recruitment` (étapes 1–2)

**RECRUITMENT_REQUESTS**

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| manager_id | uuid | NN | FK USERS — auteur (rôle `MANAGER`) |
| title | varchar(200) | NN | Intitulé du poste |
| department | varchar(150) | NN | Structure demandeuse |
| reason | text | NN | Motif |
| missions | text | N | Missions ; exigées à la soumission (règle du service) |
| status | varchar(30) | NN | §6 ; défaut `draft` |
| submitted_at | timestamptz | N | Dernière soumission |
| decided_at | timestamptz | N | Date d'approbation ou de refus |
| created_at, updated_at | timestamptz | NN | |

**RECRUITMENT_REQUEST_LOCATIONS** — lieux de la demande et nombre de postes par lieu.

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| request_id | uuid | NN | FK RECRUITMENT_REQUESTS |
| location | varchar(150) | NN | Lieu (ex. `Oran`) ; unique par demande, sans tenir compte de la casse |
| positions_count | integer | NN | `CHECK (positions_count >= 1)` |

Exemple : une demande « Technicien réseau » avec les lignes `Oran / 2` et `Tlemcen / 1` porte sur **3 postes**.

Lien avec le nombre total de postes :
- `RECRUITMENT_REQUESTS` **ne stocke plus** `positions_count` : le total est toujours **calculé** comme la somme des `positions_count` de ses lieux. Une seule source, donc aucune incohérence possible.
- L'API renvoie ce total sous le nom `positions_count` (champ calculé, en lecture seule).
- Une demande doit avoir au moins un lieu pour être soumise (R15).

Lieux des offres : une offre reprend les lieux de sa demande (lecture par jointure). Il n'y a **pas** de table de lieux par version de fiche de poste : c'est le modèle le plus simple, et une demande approuvée n'est plus modifiable (BR-02). Si le recruteur devait pouvoir adapter les lieux dans l'offre, une table dédiée serait ajoutée (❓ Q27). Rattacher un candidat retenu à un lieu précis : ❓ Q28.

**REQUEST_REVIEWS** — historique **append-only** des échanges de revue.

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| request_id | uuid | NN | FK RECRUITMENT_REQUESTS |
| author_id | uuid | NN | FK USERS — DRH, ou manager pour `clarification_answered` |
| action | varchar(30) | NN | `clarification_requested`, `clarification_answered`, `approved`, `rejected` |
| comment | text | N | Obligatoire sauf pour `approved` (`CHECK`) |
| created_at | timestamptz | NN | |

**SKILLS** — référentiel de compétences ; `name` unique sans tenir compte de la casse ; `category` N.

**RECRUITMENT_REQUEST_SKILLS** — compétences attendues par le manager ; PK `(request_id, skill_id)`.

| Colonne | Type | Null | Description |
|---|---|---|---|
| request_id | uuid | NN | FK RECRUITMENT_REQUESTS |
| skill_id | uuid | NN | FK SKILLS |
| requirement_level | varchar(20) | NN | `mandatory`, `trainable`, `optional` |
| notes | text | N | |

### 4.3 Offres et profils — module `job_postings` (étapes 3–4)

**JOB_POSTINGS** — le recrutement en cours, issu d'une demande approuvée.

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| recruitment_request_id | uuid | NN | FK RECRUITMENT_REQUESTS, unique (❓ Q3) |
| created_by | uuid | NN | FK USERS (recruteur) |
| status | varchar(30) | NN | §6 |
| created_at, updated_at | timestamptz | NN | |

**JOB_POSTING_VERSIONS** — fiche de poste versionnée ; une version `approved` ne se modifie plus.

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| job_posting_id | uuid | NN | FK JOB_POSTINGS |
| version_number | integer | NN | ≥ 1 ; unique avec `job_posting_id` |
| title | varchar(200) | NN | |
| description | text | NN | |
| responsibilities | text | N | |
| status | varchar(30) | NN | §6 |
| created_by | uuid | NN | FK USERS |
| validated_by | uuid | N | FK USERS (DRH) |
| validated_at | timestamptz | N | |
| created_at | timestamptz | NN | |

**Politique des versions**

1. **Une seule version `approved` par offre** (index unique partiel). Quand la DRH approuve une nouvelle version, l'ancienne passe à `superseded` dans la même transaction.
2. Une version `approved` ou `superseded` n'est **jamais modifiée**, ni ses exigences (`JOB_REQUIREMENTS`). Toute modification passe par une nouvelle version (copie de la précédente, puis `draft` → `pending_validation` → `approved`).
3. **Après réception de candidatures**, une nouvelle version peut être créée et validée ; elle ne touche pas aux candidatures existantes :
   - `applications.job_posting_version_id` n'est **jamais modifié** après la création de la candidature (R14) ;
   - les candidatures existantes continuent d'être évaluées avec la grille de **leur** version ;
   - les nouvelles candidatures référencent la version `approved` au moment de leur association.
4. Le statut de l'offre (`JOB_POSTINGS.status`) ne dépend pas du travail sur une nouvelle version.

**JOB_REQUIREMENTS** — compétences exigées par version ; unique `(job_posting_version_id, skill_id)` ; `requirement_type` : `mandatory` (indispensable), `trainable` (acquérable après recrutement), `optional` (souhaitable) ; `description` N.

**SEARCH_STRATEGIES**

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| job_posting_id | uuid | NN | FK JOB_POSTINGS |
| proposed_by | uuid | NN | FK USERS (recruteur) |
| validated_by | uuid | N | FK USERS (DRH) |
| status | varchar(30) | NN | §6 |
| notes | text | N | Description de la stratégie |
| review_comment | text | N | Commentaire DRH (révision/refus) |
| proposed_at, validated_at | timestamptz | N | |
| created_at | timestamptz | NN | |

**SEARCH_STRATEGY_CHANNELS** — canaux d'une stratégie ; `channel_type` varchar(50) NN (liste des valeurs : ❓ Q22) ; `details` N.

### 4.4 Candidats — modules `candidates`, `applications`, `documents` (étapes 5–6)

**CANDIDATES** — profil candidat, qui existe **avant** tout compte.

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| user_id | uuid | N | FK USERS, unique — renseigné à l'activation du compte |
| first_name, last_name | varchar(100) | NN | |
| email | varchar(255) | NN | Unique, minuscules |
| phone_number | varchar(30) | N | |
| created_at, updated_at | timestamptz | NN | |

**CANDIDATE_INVITATIONS**

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| candidate_id | uuid | NN | FK CANDIDATES |
| triggering_application_id | uuid | N | FK APPLICATIONS — candidature à l'origine de l'invitation |
| invited_by | uuid | NN | FK USERS (recruteur) |
| token_hash | varchar(128) | NN | Unique — empreinte SHA-256 ; le token brut n'est **jamais** stocké |
| expires_at | timestamptz | NN | Durée de validité : ❓ Q6 |
| used_at | timestamptz | N | Usage unique |
| revoked_at | timestamptz | N | |
| created_at | timestamptz | NN | |

L'état est **calculé**, sans colonne `status` : `revoked` si `revoked_at` ; sinon `used` si `used_at` ; sinon `expired` si `expires_at` est dépassé ; sinon `pending`.

Le workflow d'acceptation (vérification du token, création du compte `CANDIDATE`, liaison au profil) appartient au module **`candidates`**. Le module `auth` ne gère que la connexion et les JWT.

**APPLICATIONS** — un candidat pour une offre.

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| candidate_id | uuid | NN | FK CANDIDATES |
| job_posting_id | uuid | NN | FK JOB_POSTINGS |
| job_posting_version_id | uuid | NN | FK JOB_POSTING_VERSIONS — version de référence (règle R3) |
| status | varchar(30) | NN | §6 ; défaut `received` |
| screening_reason | text | N | Obligatoire si `status = 'rejected'` (`CHECK`) |
| screened_by | uuid | N | FK USERS |
| screened_at | timestamptz | N | |
| applied_at | timestamptz | N | Date de candidature d'origine (dossier préchargé) |
| created_at, updated_at | timestamptz | NN | |

Unique `(candidate_id, job_posting_id)` (❓ Q4).

**DOCUMENTS** — métadonnées ; le fichier lui-même est dans un stockage privé.

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| candidate_id | uuid | NN | FK CANDIDATES |
| application_id | uuid | N | FK APPLICATIONS (même candidat — règle R4) |
| uploaded_by | uuid | N | FK USERS ; NULL si importé par le système |
| document_type | varchar(30) | NN | `cv`, `cover_letter`, `diploma`, `other` |
| file_name | varchar(255) | NN | Nom d'origine, pour l'affichage uniquement |
| mime_type | varchar(100) | NN | Types autorisés : ❓ Q23 |
| size_bytes | bigint | NN | `> 0` ; taille max : ❓ Q23 |
| storage_key | text | NN | Unique ; clé générée par le backend |
| created_at | timestamptz | NN | |

### 4.5 Entretiens — module `interviews` (étape 7)

**AVAILABILITY_SLOTS** — plages déclarées par les évaluateurs. Ce **ne** sont **pas** les créneaux proposés au candidat.

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| evaluator_id | uuid | NN | FK USERS (rôle `EVALUATOR`) |
| starts_at, ends_at | timestamptz | NN | `ends_at > starts_at` |
| status | varchar(20) | NN | `available`, `cancelled` |
| created_at | timestamptz | NN | |

**INTERVIEWS**

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| application_id | uuid | NN | FK APPLICATIONS ; le candidat s'obtient via `applications.candidate_id` |
| created_by | uuid | NN | FK USERS (coordinateur) |
| interview_type | varchar(30) | NN | `hr`, `technical`, `complementary` |
| duration_minutes | integer | NN | `> 0` |
| mode | varchar(20) | NN | `on_site`, `remote` |
| location | varchar(255) | N | Salle ou lien de visioconférence |
| search_window_starts_at, search_window_ends_at | timestamptz | NN | Période recherchée ; fin > début |
| status | varchar(30) | NN | §6 |
| notes | text | N | |
| created_at, updated_at | timestamptz | NN | |

**INTERVIEW_EVALUATORS** — PK `(interview_id, evaluator_id)` ; `assigned_by` NN ; `assigned_at` NN.

**INTERVIEW_SLOTS** — créneaux **calculés par le backend** et proposés au candidat.

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| interview_id | uuid | NN | FK INTERVIEWS |
| time_request_id | uuid | N | FK INTERVIEW_TIME_REQUESTS — si le créneau répond à une demande |
| starts_at, ends_at | timestamptz | NN | `ends_at > starts_at` |
| status | varchar(20) | NN | §6 |
| expires_at | timestamptz | NN | Fin de validité de la proposition (durée : ❓ Q7) |
| selected_by | uuid | N | FK USERS (compte candidat) |
| selected_at | timestamptz | N | Renseigné si et seulement si `status = 'selected'` |
| created_at | timestamptz | NN | |

**INTERVIEW_TIME_REQUESTS** — demande du candidat quand aucun créneau ne convient, ou demande de report.

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| interview_id | uuid | NN | FK INTERVIEWS |
| requested_by | uuid | NN | FK USERS |
| request_type | varchar(30) | NN | `no_suitable_slot`, `reschedule` |
| reason | text | N | Obligatoire pour `reschedule` |
| status | varchar(20) | NN | §6 |
| handled_by | uuid | N | FK USERS (coordinateur) |
| created_at | timestamptz | NN | |
| resolved_at | timestamptz | N | |

**INTERVIEW_PREFERRED_SLOTS** — plages préférées d'une demande (au moins une) : `time_request_id` FK NN, `starts_at`, `ends_at` NN, `ends_at > starts_at`.

### 4.6 Évaluations — module `evaluations` (étape 8)

**EVALUATION_CRITERIA** — grille par version de fiche de poste, **préparée par le manager** auteur de la demande (R13).

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| job_posting_version_id | uuid | NN | FK JOB_POSTING_VERSIONS |
| created_by | uuid | NN | FK USERS — manager auteur de la demande (R13) |
| name | varchar(150) | NN | Unique avec `job_posting_version_id` |
| description | text | N | |
| weight | numeric(5,2) | NN | `> 0` |
| max_score | numeric(5,2) | NN | `> 0` (échelle : ❓ Q11) |

**EVALUATIONS**

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| interview_id | uuid | NN | FK INTERVIEWS |
| evaluator_id | uuid | NN | FK USERS — doit être affecté à l'entretien (règle R6) ; unique `(interview_id, evaluator_id)` |
| status | varchar(20) | NN | `draft`, `submitted` |
| recommendation | varchar(40) | N | `recommended`, `recommended_with_reservations`, `not_recommended` 🟡 ; obligatoire si `submitted` |
| comments | text | N | |
| submitted_at | timestamptz | N | Renseigné si et seulement si `status = 'submitted'` |
| created_at, updated_at | timestamptz | NN | |

**EVALUATION_SCORES** — unique `(evaluation_id, criterion_id)` ; `score numeric(5,2)` NN, `>= 0` et `<= max_score` du critère (règle R7) ; `comment` N.

Le score global pondéré est **calculé** à la lecture, pas stocké.

### 4.7 Décisions — module `decisions` (étape 9)

**DECISIONS**

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| job_posting_id | uuid | NN | FK JOB_POSTINGS |
| proposed_by | uuid | NN | FK USERS (recruteur) |
| outcome | varchar(30) | NN | `candidates_selected`, `no_candidate_selected` |
| status | varchar(30) | NN | §6 |
| approval_round | integer | NN | Tour d'approbation en cours ; défaut 0, +1 à chaque soumission |
| summary | text | N | Synthèse des évaluations ; exigée à la soumission |
| reason | text | N | Obligatoire si `no_candidate_selected` (`CHECK`) |
| submitted_at, finalized_at | timestamptz | N | `finalized_at` renseigné si et seulement si `status = 'finalized'` |
| created_at | timestamptz | NN | |

**DECISION_SELECTIONS** — candidatures retenues par une décision.

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| decision_id | uuid | NN | FK DECISIONS |
| application_id | uuid | NN | FK APPLICATIONS — de la même offre que la décision (règle R8) |
| comment | text | N | |

Unique `(decision_id, application_id)`. Chaque ligne est **un candidat retenu**. Pas de suppléants au MVP (❓ Q13) : s'ils deviennent nécessaires, une colonne `selection_type` sera ajoutée.

**DECISION_APPROVALS**

| Colonne | Type | Null | Description |
|---|---|---|---|
| id | uuid | NN | PK |
| decision_id | uuid | NN | FK DECISIONS |
| required_role_id | uuid | NN | FK ROLES (`HR` ou `MANAGER`) |
| approval_round | integer | NN | Tour d'approbation (copie de `decisions.approval_round` à la soumission) |
| approver_id | uuid | N | FK USERS — renseigné quand l'approbateur agit |
| status | varchar(30) | NN | §6 |
| comment | text | N | Obligatoire si `rejected` ou `revision_requested` |
| decided_at | timestamptz | N | |

Règles d'approbation :
- Unique `(decision_id, required_role_id, approval_round)` : **au plus une** approbation par rôle et par tour.
- À chaque soumission, le service incrémente `approval_round` et crée **exactement deux** lignes `pending` : une `HR`, une `MANAGER` (R10).
- L'approbation `MANAGER` ne peut être donnée que par le **manager auteur de la demande** d'origine ; l'approbation `HR` par un utilisateur `HR`.
- La décision est finalisée seulement quand les **deux** approbations du tour en cours sont `approved`.
- `revision_requested` ramène la décision en `draft` ; à la nouvelle soumission, un nouveau tour commence et **les deux** approbations sont redemandées, même celle déjà donnée. Les lignes des tours précédents restent comme historique.
- `rejected` rend la décision `rejected` (fin) ; l'autre approbation du tour reste `pending` et n'a plus d'effet.

### 4.8 Communication et traçabilité — modules `notifications`, `audit`

**NOTIFICATIONS** — notifications in-app : `recipient_id` FK USERS NN ; `event_type` NN (ex. `request.clarification_requested`) ; `title`, `message` NN ; `related_entity_type` + `related_entity_id` N (simple référence, pas de FK) ; `read_at` N.

**EMAIL_LOGS** — une ligne par **tentative** d'envoi.

| Colonne | Type | Null | Description |
|---|---|---|---|
| notification_id | uuid | N | FK NOTIFICATIONS |
| invitation_id | uuid | N | FK CANDIDATE_INVITATIONS |
| recipient_email | varchar(255) | NN | |
| email_type | varchar(50) | NN | `candidate_invitation` (seul type au MVP) |
| status | varchar(20) | NN | §6 |
| attempt_number | integer | NN | ≥ 1 |
| provider_message_id | varchar(255) | N | |
| error_message | text | N | Message technique, **sans** secret ni lien d'invitation |
| sent_at | timestamptz | N | |

`CHECK (num_nonnulls(notification_id, invitation_id) = 1)` : chaque tentative a exactement une origine.

**AUDIT_LOGS** — journal **append-only** des actions métier.

| Colonne | Type | Null | Description |
|---|---|---|---|
| actor_user_id | uuid | N | FK USERS ; NULL pour une action du système |
| actor_type | varchar(20) | NN | `user`, `system` |
| source | varchar(20) | NN | `web`, `ai_assistant`, `system` |
| action | varchar(100) | NN | ex. `recruitment_request.approved` |
| entity_type | varchar(50) | NN | Type de l'entité concernée |
| entity_id | uuid | NN | Identifiant de l'entité (pas de FK : l'entité peut être de n'importe quel type) |
| details | jsonb | N | Informations utiles, **sans** données sensibles |
| created_at | timestamptz | NN | |

---

## 5. Relations et cardinalités

| Relation | Cardinalité | Colonne | Remarque |
|---|---|---|---|
| USERS – ROLES | ~~N–N~~ | `USERS.role` | ⛔ Remplacé : un seul rôle par utilisateur ([ADR-018](../ARCHITECTURE-DECISIONS.md#adr-018--un-seul-rôle-par-utilisateur)) |
| USERS → RECRUITMENT_REQUESTS | 1–N | `manager_id` | |
| RECRUITMENT_REQUESTS → REQUEST_REVIEWS | 1–N | `request_id` | Historique |
| RECRUITMENT_REQUESTS → RECRUITMENT_REQUEST_LOCATIONS | 1–1..N | `request_id` | Total des postes = somme des lieux |
| RECRUITMENT_REQUESTS – SKILLS | N–N | `RECRUITMENT_REQUEST_SKILLS` | |
| RECRUITMENT_REQUESTS → JOB_POSTINGS | 1–0..1 | `recruitment_request_id` (unique) | ❓ Q3 |
| JOB_POSTINGS → JOB_POSTING_VERSIONS | 1–1..N | `job_posting_id` | Une seule `approved` à la fois |
| JOB_POSTING_VERSIONS – SKILLS | N–N | `JOB_REQUIREMENTS` | |
| JOB_POSTINGS → SEARCH_STRATEGIES | 1–N | `job_posting_id` | Une seule `approved` à la fois |
| SEARCH_STRATEGIES → CHANNELS | 1–1..N | `strategy_id` | |
| USERS – CANDIDATES | 0..1–0..1 | `candidates.user_id` (unique, nullable) | Compte créé à l'activation ✅ |
| CANDIDATES → CANDIDATE_INVITATIONS | 1–N | `candidate_id` | Une seule active à la fois |
| CANDIDATES → APPLICATIONS | 1–N | `candidate_id` | Un candidat n'est pas dupliqué ✅ |
| JOB_POSTINGS → APPLICATIONS | 1–N | `job_posting_id` | |
| JOB_POSTING_VERSIONS → APPLICATIONS | 1–N | `job_posting_version_id` | |
| CANDIDATES → DOCUMENTS | 1–N | `candidate_id` | |
| APPLICATIONS → DOCUMENTS | 0..1–N | `application_id` | |
| USERS → AVAILABILITY_SLOTS | 1–N | `evaluator_id` | |
| APPLICATIONS → INTERVIEWS | 1–N | `application_id` | Plusieurs entretiens ✅ |
| INTERVIEWS – USERS (évaluateurs) | N–N | `INTERVIEW_EVALUATORS` | |
| INTERVIEWS → INTERVIEW_SLOTS | 1–N | `interview_id` | Un seul `selected` |
| INTERVIEWS → INTERVIEW_TIME_REQUESTS | 1–N | `interview_id` | Une seule `pending` à la fois |
| INTERVIEW_TIME_REQUESTS → PREFERRED_SLOTS | 1–1..N | `time_request_id` | |
| JOB_POSTING_VERSIONS → EVALUATION_CRITERIA | 1–N | | |
| INTERVIEWS → EVALUATIONS | 1–N | `interview_id` | Une par évaluateur affecté |
| EVALUATIONS – CRITERIA | N–N | `EVALUATION_SCORES` | |
| JOB_POSTINGS → DECISIONS | 1–N | `job_posting_id` | Une seule décision active |
| DECISIONS – APPLICATIONS | N–N | `DECISION_SELECTIONS` | Aucune si `no_candidate_selected` |
| DECISIONS → DECISION_APPROVALS | 1–N | `decision_id` | Exactement 2 par tour (DRH + manager) ✅ |
| USERS → NOTIFICATIONS | 1–N | | |
| NOTIFICATIONS / INVITATIONS → EMAIL_LOGS | 1–N | | Exactement une origine |
| USERS → AUDIT_LOGS | 0..1–N | `actor_user_id` | |

---

## 6. Statuts et transitions

**Source de vérité des statuts** pour tous les documents et pour le code (`StrEnum`).

| Entité | Valeurs |
|---|---|
| RecruitmentRequest | `draft`, `submitted`, `needs_clarification`, `approved`, `rejected`, `cancelled` ✅ |
| RequestReview.action | `clarification_requested`, `clarification_answered`, `approved`, `rejected` |
| JobPosting | `draft`, `profile_pending_validation`, `in_progress`, `closed`, `cancelled` |
| JobPostingVersion | `draft`, `pending_validation`, `approved`, `changes_requested`, `superseded` |
| SearchStrategy | `draft`, `proposed`, `needs_revision`, `approved`, `rejected` |
| CandidateInvitation (calculé) | `pending`, `used`, `expired`, `revoked` |
| Application | `received`, `under_review`, `preselected`, `rejected`, `interview_stage`, `selected`, `not_selected` |
| AvailabilitySlot | `available`, `cancelled` |
| Interview | `draft`, `awaiting_candidate`, `scheduled`, `completed`, `cancelled`, `needs_rescheduling` |
| InterviewSlot | `proposed`, `selected`, `expired`, `withdrawn` |
| InterviewTimeRequest | `pending`, `accepted`, `rejected`, `fulfilled`, `cancelled` |
| Evaluation | `draft`, `submitted` |
| Decision.outcome | `candidates_selected`, `no_candidate_selected` |
| Decision.status | `draft`, `pending_approvals`, `finalized`, `rejected`, `cancelled` |
| DecisionApproval | `pending`, `approved`, `rejected`, `revision_requested` |
| EmailLog | `pending`, `sent`, `failed` |

### 6.1 Demande de recrutement

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> submitted : le manager soumet
    draft --> cancelled : le manager annule
    submitted --> needs_clarification : la DRH demande des précisions
    needs_clarification --> submitted : le manager répond et resoumet
    needs_clarification --> cancelled : le manager annule
    submitted --> approved : la DRH approuve
    submitted --> rejected : la DRH refuse
    approved --> [*]
    rejected --> [*]
    cancelled --> [*]
```

`needs_clarification` n'est **jamais** présenté comme un refus ✅.

### 6.2 Entretien

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> awaiting_candidate : créneaux générés
    awaiting_candidate --> scheduled : le candidat choisit un créneau
    awaiting_candidate --> needs_rescheduling : aucun créneau ne convient
    scheduled --> needs_rescheduling : report accepté ou désistement
    needs_rescheduling --> awaiting_candidate : nouveaux créneaux générés
    scheduled --> completed : entretien réalisé
    draft --> cancelled
    awaiting_candidate --> cancelled
    scheduled --> cancelled
    needs_rescheduling --> cancelled
    completed --> [*]
    cancelled --> [*]
```

### 6.3 Décision finale

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> pending_approvals : le recruteur soumet
    pending_approvals --> finalized : DRH et manager approuvent
    pending_approvals --> draft : une révision est demandée
    pending_approvals --> rejected : un approbateur refuse
    draft --> cancelled
    finalized --> [*]
    rejected --> [*]
    cancelled --> [*]
```

Chaque passage à `pending_approvals` ouvre un **nouveau tour** d'approbation (`approval_round`) avec une approbation DRH et une approbation manager.

À la finalisation, dans la même transaction : les candidatures présentes dans `DECISION_SELECTIONS` passent à `selected`, les autres candidatures encore actives de l'offre à `not_selected`, et l'offre à `closed`.

---

## 7. Contraintes, règles et index

### 7.1 Unicité

| Table | Contrainte |
|---|---|
| USERS | email unique (minuscules) |
| ROLES | `code` unique |
| SKILLS | `name` unique (sans tenir compte de la casse) |
| RECRUITMENT_REQUEST_LOCATIONS | `(request_id, location)` (sans tenir compte de la casse) |
| JOB_POSTINGS | `recruitment_request_id` unique |
| JOB_POSTING_VERSIONS | `(job_posting_id, version_number)` ; index unique partiel `(job_posting_id) WHERE status = 'approved'` |
| JOB_REQUIREMENTS | `(job_posting_version_id, skill_id)` |
| SEARCH_STRATEGIES | index unique partiel `(job_posting_id) WHERE status = 'approved'` |
| CANDIDATES | email unique ; `user_id` unique |
| CANDIDATE_INVITATIONS | `token_hash` unique ; index unique partiel `(candidate_id) WHERE used_at IS NULL AND revoked_at IS NULL` |
| APPLICATIONS | `(candidate_id, job_posting_id)` |
| DOCUMENTS | `storage_key` unique |
| INTERVIEW_SLOTS | index unique partiel `(interview_id) WHERE status = 'selected'` |
| INTERVIEW_TIME_REQUESTS | index unique partiel `(interview_id) WHERE status = 'pending'` |
| EVALUATION_CRITERIA | `(job_posting_version_id, name)` |
| EVALUATIONS | `(interview_id, evaluator_id)` |
| EVALUATION_SCORES | `(evaluation_id, criterion_id)` |
| DECISIONS | index unique partiel `(job_posting_id) WHERE status IN ('draft', 'pending_approvals', 'finalized')` |
| DECISION_SELECTIONS | `(decision_id, application_id)` |
| DECISION_APPROVALS | `(decision_id, required_role_id, approval_round)` |

> **Index unique partiel** : une règle d'unicité qui ne s'applique qu'aux lignes remplissant une condition. Exemple : un entretien peut avoir plusieurs créneaux, mais **un seul** au statut `selected`. C'est PostgreSQL lui-même qui bloque un double clic.

### 7.2 Contraintes CHECK

- Colonnes de statut et de type : valeurs du §6.
- Intervalles : `ends_at > starts_at` ; fin de fenêtre > début de fenêtre.
- Nombres : `positions_count >= 1`, `version_number >= 1`, `duration_minutes > 0`, `size_bytes > 0`, `attempt_number >= 1`, `weight > 0`, `max_score > 0`, `score >= 0`.
- Motifs obligatoires : `screening_reason` si candidature `rejected` ; `comment` de revue sauf `approved` ; `reason` d'une demande `reschedule` ; `reason` d'une décision `no_candidate_selected` ; `comment` d'une approbation `rejected`/`revision_requested`.
- Cohérence statut/date : `selected_at` ↔ `selected`, `submitted_at` ↔ évaluation `submitted`, `finalized_at` ↔ `finalized`, `approver_id` et `decided_at` renseignés ↔ approbation non `pending`.
- `evaluations` : `recommendation` obligatoire si `submitted`.
- `email_logs` : exactement une origine.
- `audit_logs` : `actor_user_id` renseigné ↔ `actor_type = 'user'`.

### 7.3 Règles appliquées par les services

Ces règles concernent **plusieurs tables** : une contrainte `CHECK` ne peut pas les exprimer. Elles sont codées dans les services et **chacune a un test**.

| # | Règle |
|---|---|
| R1 | L'auteur d'une demande a le rôle `MANAGER` ; une revue `clarification_requested`/`approved`/`rejected` est faite par un `HR` ; `clarification_answered` par le manager auteur |
| R2 | Une offre n'est créée qu'à partir d'une demande `approved` |
| R3 | `applications.job_posting_version_id` est une version `approved` **de la même offre** que `applications.job_posting_id` |
| R4 | `documents.application_id`, s'il est renseigné, appartient au même candidat |
| R5 | Un créneau proposé ou confirmé : dure `duration_minutes`, est dans la fenêtre de recherche, est couvert par une disponibilité `available` de **chaque** évaluateur affecté (❓ Q9), et ne chevauche **aucun** entretien `scheduled` : ni d'un évaluateur affecté, ni **du candidat** de la candidature (toutes ses candidatures confondues, via `applications.candidate_id`). Vérifié à la génération **et** revérifié à la confirmation |
| R6 | Seul un évaluateur affecté (`INTERVIEW_EVALUATORS`) peut créer une évaluation pour l'entretien |
| R7 | Un critère noté appartient à la version de la candidature évaluée ; `score <= max_score` ; tous les critères notés avant soumission (❓ Q12) |
| R8 | Une sélection référence une candidature de la même offre que la décision |
| R9 | `candidates_selected` ⇒ au moins une sélection, et pas plus que le nombre total de postes de la demande (somme des lieux) ; `no_candidate_selected` ⇒ aucune sélection |
| R10 | À chaque soumission : un nouveau tour, exactement une approbation `HR` et une approbation `MANAGER`. L'approbation `MANAGER` est donnée par le manager auteur de la demande ; l'approbation `HR` par un utilisateur `HR`. Une décision révisée repasse par les deux approbations |
| R11 | Un candidat ne lit que les données liées à son compte (`candidates.user_id`) |
| R12 | Avant de créer une invitation, le service révoque l'invitation encore active du candidat |
| R13 | La grille (`EVALUATION_CRITERIA`) d'une version est créée et modifiée par le manager auteur de la demande (autres rôles : ❓ Q26) ; elle n'est plus modifiable dès qu'une évaluation l'utilisant est soumise |
| R14 | `applications.job_posting_version_id` n'est jamais modifié après la création de la candidature |
| R15 | Une demande ne peut être soumise que si elle a au moins un lieu |

### 7.4 Index

PostgreSQL **n'indexe pas automatiquement** les clés étrangères : on ajoute un index sur chaque FK utilisée pour filtrer ou joindre, plus :

| Index | Usage |
|---|---|
| `recruitment_requests (manager_id, status)` | Tableau de bord manager |
| `recruitment_requests (status, submitted_at)` | File d'attente DRH |
| `applications (job_posting_id, status)` | Présélection |
| `applications (candidate_id)` | Espace candidat ; conflits d'entretiens du candidat |
| `availability_slots (evaluator_id, starts_at)` | Calcul des créneaux |
| `interview_evaluators (evaluator_id)` | Agenda / conflits d'un évaluateur |
| `interview_slots (interview_id, status)` | Propositions |
| `notifications (recipient_id, read_at)` | Notifications non lues |
| `audit_logs (entity_type, entity_id, created_at)` | Historique d'une entité |

### 7.5 Suppression

Principe : **l'historique métier ne se supprime pas**. On change un statut (`cancelled`, `closed`) ou on désactive (`is_active = false`).

| Type de lien | `ON DELETE` | Tables |
|---|---|---|
| Élément qui n'a pas de sens sans son parent | `CASCADE` | `USER_ROLES`, `RECRUITMENT_REQUEST_LOCATIONS`, `RECRUITMENT_REQUEST_SKILLS`, `JOB_REQUIREMENTS`, `SEARCH_STRATEGY_CHANNELS`, `INTERVIEW_PREFERRED_SLOTS`, `EVALUATION_SCORES` |
| Tout le reste | `RESTRICT` (défaut) | En particulier toutes les FK vers `USERS`, `APPLICATIONS`, `EVALUATIONS`, `DECISIONS` |

- Aucun endpoint de suppression physique pour les utilisateurs, candidatures, évaluations, décisions et journaux.
- `AUDIT_LOGS` et `REQUEST_REVIEWS` : ni modification ni suppression.
- Supprimer une ligne ne supprime jamais automatiquement un fichier du stockage.
- Conservation et effacement des données candidats : ❓ Q15.

---

## 8. Opérations transactionnelles

| Opération | Ce que fait la transaction |
|---|---|
| Acceptation d'une invitation (module `candidates`) | Verrouiller l'invitation (`SELECT … FOR UPDATE`), vérifier qu'elle est `pending`, créer `USERS` + rôle `CANDIDATE`, renseigner `candidates.user_id`, poser `used_at`, écrire l'audit. Email déjà utilisé par un compte : ❓ Q5 |
| Sélection d'un créneau | Voir §8.1 |
| Finalisation d'une décision | Verrouiller la décision, vérifier les deux approbations **du tour en cours**, mettre à jour décision, candidatures et offre, écrire l'audit |
| Toute action métier | Une opération complète = **une** transaction, validée ou annulée par le service de premier niveau ; l'audit est écrit dans cette même transaction ([architecture §6.1](BACKEND-ARCHITECTURE.md#61-frontière-de-transaction)) |
| Email | Envoyé **après** la validation (commit) ; un échec ne remet pas en cause l'action ; il est consigné dans `EMAIL_LOGS` |

### 8.1 Confirmer un créneau : ordre de verrouillage

Deux confirmations simultanées peuvent concerner le même évaluateur (deux entretiens différents) ou le même candidat (deux candidatures différentes). Pour l'empêcher **sans interblocage**, toutes les opérations qui confirment ou déplacent un entretien verrouillent les participants **dans le même ordre** :

1. La ligne `CANDIDATES` du candidat (obtenue via `interviews.application_id → applications.candidate_id`).
2. Les lignes `USERS` de **tous** les évaluateurs affectés, **par `id` croissant**.
3. La ligne `INTERVIEWS`.
4. La ligne `INTERVIEW_SLOTS` choisie.

Ensuite, toujours dans la même transaction :

5. Revérifier : créneau `proposed` et non expiré ; disponibilités des évaluateurs ; **aucun** entretien `scheduled` qui chevauche, ni pour un évaluateur, ni pour le candidat (R5).
6. Passer le créneau à `selected`, les autres créneaux `proposed` de l'entretien à `withdrawn`, l'entretien à `scheduled`.
7. Écrire l'audit et les notifications in-app, puis valider (commit).

Les verrous sont posés avec `SELECT … FOR UPDATE` et libérés automatiquement à la fin de la transaction. L'index unique partiel « un seul créneau `selected` par entretien » bloque en plus un éventuel double clic.

---

## 9. Questions métier ouvertes

Ces points ne sont **pas tranchés**. Les options sont listées pour préparer la discussion ; aucune n'est retenue tant que l'équipe (et la DRH si besoin) n'a pas décidé.

| # | Question | Options envisagées |
|---|---|---|
| Q1 | Qui crée les comptes internes et attribue les rôles ? | Rôle `ADMIN` dédié · DRH · script d'initialisation seulement |
| Q2 | Un manager voit-il les demandes des autres managers de sa structure ? | Seulement les siennes · toute sa structure |
| Q3 | Une demande peut-elle produire plusieurs offres ? | Non (1–0..1, modèle actuel) · oui (1–N) |
| Q4 | Un candidat peut-il avoir deux candidatures à la même offre ? | Non (contrainte actuelle) · oui |
| Q5 | Que faire si l'email d'un candidat est déjà utilisé par un compte interne ? | Refuser et alerter le recruteur · lier les deux |
| Q6 | Durée de validité d'une invitation ? | À fixer (heures/jours) |
| Q7 | Durée de validité d'un créneau proposé ? | À fixer |
| Q8 | Combien de créneaux proposer au candidat ? | Nombre fixe · choisi par le coordinateur |
| Q9 | Tous les évaluateurs affectés sont-ils obligatoires pour un créneau ? | Tous · une partie (colonne « requis » à ajouter) |
| Q10 | Le coordinateur peut-il initier un report sans demande du candidat ? | Oui · non |
| Q11 | Échelle de notation des critères ? | 0–5 · 0–10 · 0–20 · libre par critère |
| Q12 | Tous les critères doivent-ils être notés pour soumettre ? | Oui · non |
| Q13 | Faut-il gérer des suppléants après le MVP ? | Hors MVP (décidé le 2026-12-21) ; à réévaluer avec la DRH |
| Q14 | Un candidat peut-il se retirer (statut `withdrawn`) ? | Oui · non |
| Q15 | Durée de conservation et anonymisation des données candidats (loi algérienne 18-07) ? | À définir avec la DRH |
| Q16 | Le manager consulte-t-il les CV et les évaluations ? | Oui, après présélection · seulement la synthèse · non |
| Q17 | Que se passe-t-il quand un évaluateur se désiste après confirmation ? | Entretien `needs_rescheduling` · remplacement d'évaluateur |
| Q18 | Fuseau horaire d'affichage ? | `Africa/Algiers` · fuseau de l'utilisateur |
| Q22 | Liste des canaux de recherche (`channel_type`) ? | À fixer avec la DRH |
| Q23 | Types et taille maximale des documents ? | À fixer (ex. PDF/DOCX) |
| Q25 | Que faire si le candidat n'a pas encore activé son compte quand des créneaux lui sont proposés ? | Attendre l'activation · renvoyer l'invitation · autre canal |
| Q26 | En plus du manager, la DRH ou le recruteur peuvent-ils modifier la grille d'évaluation ? | Manager seul · manager + DRH · manager + recruteur |
| Q27 | Le recruteur doit-il pouvoir adapter les lieux de l'offre par rapport à la demande ? | Non (modèle actuel) · oui (table de lieux par offre) |
| Q28 | Un candidat retenu doit-il être rattaché à un lieu précis de la demande ? | Non (modèle actuel) · oui (`location_id` dans `DECISION_SELECTIONS`) |

Q19 à Q21 et Q24 portent sur le produit et sont dans le [PRD §14](../../PRD.md#14-hypothèses-et-questions-ouvertes).

---

## 10. Hors du modèle MVP

Pas de table `EMPLOYEES` (après embauche), pas de disponibilités récurrentes, pas de synchronisation Google/Outlook, pas de table de refresh tokens (❓ A3 dans le [contrat API](../API-CONTRACT.md#8-points-à-valider-avec-le-frontend-et-lia)), pas de stockage vectoriel sans demande validée de l'équipe IA.
