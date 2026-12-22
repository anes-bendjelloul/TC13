# DOXA — Ce qu'il faut implémenter dans PostgreSQL

> **Public** : la personne qui crée la base de données officielle de DOXA.
> **Objectif** : obtenir une base PostgreSQL **directement compatible avec le backend existant** (FastAPI + SQLModel), sans modifier le code.
> **Base de référence** : l'ERD « Updated ERD (with AHP) » du 21/12/2026 (17 tables) et le code du backend (`app/db/models.py`, `app/core/enums.py`).
> **Version de PostgreSQL** : 13 ou plus (la fonction `gen_random_uuid()` y est intégrée). Le backend est testé avec PostgreSQL 19.

Le script SQL de la section 6 a été **exécuté sur une base vide**, puis l'API a été branchée dessus et la collection Bruno complète a été rejouée (91 endpoints, 194 requêtes). Le résultat est donné en section 9.

---

## Sommaire

1. [Règles générales](#1-règles-générales)
2. [Valeurs autorisées (enums)](#2-valeurs-autorisées-enums)
3. [Les 17 tables](#3-les-17-tables)
4. [Contraintes importantes](#4-contraintes-importantes)
5. [Index](#5-index)
6. [Script SQL complet](#6-script-sql-complet)
7. [Utilisateur PostgreSQL de l'API](#7-utilisateur-postgresql-de-lapi)
8. [Ce qu'il ne faut PAS faire](#8-ce-quil-ne-faut-pas-faire)
9. [Vérifier que la base est compatible](#9-vérifier-que-la-base-est-compatible)
10. [Points à confirmer avec l'équipe](#10-points-à-confirmer-avec-léquipe)

---

## 1. Règles générales

| Règle | Pourquoi |
|---|---|
| **Noms des tables et des colonnes exactement ceux de l'ERD**, en minuscules, avec des `_` | Le backend les utilise tels quels ; un autre nom provoque une erreur 500. |
| **Clés primaires en `uuid`** | Le backend génère les identifiants lui-même. Un `DEFAULT gen_random_uuid()` est accepté, mais pas `serial` ni `bigint`. |
| **Dates et heures en `timestamptz`** (avec fuseau horaire) | Le backend écrit en UTC. Sans fuseau, les heures seraient décalées. |
| **Dates seules en `date`** | `desired_start_date`, `closing_date`, `hire_date`. |
| **Colonnes JSON en `jsonb`** (et non `json` ou `text`) | Avec `text`, le backend recevrait des chaînes au lieu de listes, et la lecture échouerait. |
| **Un champ JSONB vide peut contenir la valeur JSON `null`** (et non un `NULL` SQL) | Le backend (SQLAlchemy) écrit `'null'::jsonb` quand la valeur est absente. Toute contrainte sur `jsonb_typeof(...)` doit donc accepter `'null'`, sinon les créations sont refusées. Pour chercher ces lignes : `col IS NULL OR col = 'null'::jsonb`. |
| **Valeurs d'enum en `varchar` + `CHECK`**, en MAJUSCULES | Le backend envoie exactement les valeurs de la section 2. Un type `ENUM` PostgreSQL fonctionnerait aussi, mais il est plus difficile à faire évoluer. |
| **Nombres décimaux en `numeric`** sans précision réduite | Les poids AHP ont 6 décimales et leur somme doit faire exactement 1 ; le score IA est décimal (82.5). |
| **Contraintes nommées** (`uq_…`, `ck_…`, `fk_…`) | En cas de violation, l'API renvoie une erreur 409 qui cite le nom de la contrainte : un nom clair aide à comprendre. |
| **Pas de suppression en cascade inattendue ni de trigger qui change un statut** | Le backend gère seul les statuts ; une modification cachée casserait les workflows. |

---

## 2. Valeurs autorisées (enums)

Elles viennent de `app/core/enums.py`. **Si vous changez une valeur ici, il faut aussi la changer dans le backend.**

| Colonne | Valeurs autorisées |
|---|---|
| `users.role` | `MANAGER`, `HR`, `RECRUITER`, `INTERNAL_EVALUATOR`, `OPERATIONAL_EVALUATOR`, `CANDIDATE`, `EMPLOYEE` |
| `job_skills.family` | `TECHNICAL`, `BEHAVIORAL` |
| `job_skills.category` | `MUST_HAVE`, `NICE_TO_HAVE` |
| `recruitment_requests.reason` | `DEPARTURE`, `NEW_POSITION`, `ACTIVITY_INCREASE`, `OTHER` (ou NULL) |
| `recruitment_requests.urgency` | `LOW`, `NORMAL`, `HIGH`, `CRITICAL` (ou NULL) |
| `recruitment_requests.contract_type`, `job_postings.contract_type` | `CDI`, `CDD`, `INTERNSHIP`, `FREELANCE` (ou NULL) |
| `recruitment_requests.status` | `DRAFT`, `SUBMITTED`, `NEEDS_CLARIFICATION`, `APPROVED`, `REJECTED`, `CANCELLED` |
| `job_postings.status` | `DRAFT`, `PENDING_APPROVAL`, `PUBLISHED`, `CLOSED`, `CANCELLED` |
| éléments de `job_postings.distribution_channels` (JSON) | `INTERNAL`, `JOB_BOARD`, `PROFESSIONAL_NETWORK`, `RECRUITMENT_AGENCY` |
| éléments de `job_postings.required_documents` (JSON) | `CV`, `COVER_LETTER`, `DIPLOMA`, `OTHER` |
| `applications.status` | `RECEIVED`, `SHORTLISTED`, `REJECTED`, `IN_EVALUATION`, `EVALUATED`, `HIRED`, `NOT_SELECTED`, `WITHDRAWN` |
| `interviews.status` | `PROPOSED`, `CONFIRMED`, `RESCHEDULE_REQUESTED`, `COMPLETED`, `CANCELLED` |
| `evaluations.recommendation` | `RECOMMENDED`, `RECOMMENDED_WITH_RESERVATIONS`, `NOT_RECOMMENDED` (ou NULL tant que c'est un brouillon) |
| `decisions.decision` | `HIRE`, `REJECT`, `NO_HIRE` |
| `documents.document_type` | `CV`, `COVER_LETTER`, `DIPLOMA`, `OTHER` |
| `employees.employment_status` | `ACTIVE`, `ON_PROBATION`, `TERMINATED` |

**Colonnes sans liste fermée : ne mettez pas de CHECK.**

- `audit_logs.action` : valeurs du type `entité.verbe`, par exemple `application.shortlisted` (39 caractères au maximum aujourd'hui) ;
- `audit_logs.entity_type` : par exemple `recruitment_request` ;
- `job_criteria.category` : texte libre ;
- `documents.storage_provider` : `local` aujourd'hui, peut-être `s3` plus tard.

---

## 3. Les 17 tables

Notation : **O** = obligatoire (`NOT NULL`), *f* = facultatif (NULL autorisé). Le type proposé tient compte des longueurs maximales que l'API accepte.

### 3.1 `users` — comptes de connexion

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `id` | uuid | O | PK |
| `first_name`, `last_name` | varchar(255) | O | |
| `email` | varchar(320) | O | **UNIQUE**, toujours en minuscules (le backend les met en minuscules) |
| `password_hash` | text | O | Hash Argon2 de 97 caractères ; ne jamais stocker un mot de passe en clair |
| `role` | varchar(30) | O | Enum `role` |
| `is_active` | boolean | O | défaut `true` |
| `created_at`, `updated_at` | timestamptz | O | défaut `now()` |

### 3.2 `structures` — organigramme

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `id` | uuid | O | PK |
| `name` | varchar(255) | O | |
| `description` | text | f | |
| `parent_structure_id` | uuid | f | FK → `structures.id` ; NULL = structure racine |
| `created_at`, `updated_at` | timestamptz | O | |

### 3.3 `recruitment_requests` — demandes du manager

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `id` | uuid | O | PK |
| `structure_id` | uuid | O | FK → `structures.id` |
| `manager_id` | uuid | O | FK → `users.id` |
| `title` | varchar(255) | O | |
| `reason` | varchar(30) | f | Enum `reason` |
| `number_of_positions` | integer | O | entre 1 et 1000 |
| `responsibilities` | text | f | |
| `contract_type` | varchar(30) | f | Enum `contract_type` |
| `desired_start_date` | date | f | |
| `urgency` | varchar(30) | f | Enum `urgency` |
| `status` | varchar(30) | O | Enum `status` |
| `hr_comment` | text | f | |
| `decided_by` | uuid | f | FK → `users.id` |
| `decision_date` | timestamptz | f | |
| `need_summary` | text | f | |
| `missions` | jsonb | f | **liste de textes** : `["…", "…"]` |
| `experience_level`, `required_education` | varchar(255) | f | |
| `team_context`, `constraints` | text | f | |
| `created_at`, `updated_at` | timestamptz | O | |

> Un brouillon peut être incomplet. C'est pourquoi la plupart des colonnes sont facultatives : le backend vérifie la complétude au moment de la soumission.

### 3.4 `job_skills` — compétences d'une demande

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `id` | uuid | O | PK |
| `recruitment_request_id` | uuid | O | FK → `recruitment_requests.id` |
| `name` | varchar(255) | O | |
| `family` | varchar(30) | O | Enum `family` |
| `category` | varchar(30) | O | Enum `category` |
| `required_level`, `learning_time` | varchar(255) | f | |
| `needed_day_one`, `learnable_after_hiring`, `internal_training` | boolean | O | défaut `false` |
| `justification` | text | f | |

> ⚠️ Le backend **supprime** des lignes de cette table (`DELETE`), lorsqu'un manager retire une compétence de sa demande.

### 3.5 `job_postings` — offres d'emploi

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `id` | uuid | O | PK |
| `recruitment_request_id` | uuid | O | FK → `recruitment_requests.id` |
| `created_by` | uuid | O | FK → `users.id` |
| `approved_by` | uuid | f | FK → `users.id` |
| `title` | varchar(255) | O | |
| `description`, `responsibilities` | text | f | |
| `location` | varchar(255) | f | |
| `contract_type` | varchar(30) | f | Enum `contract_type` |
| `required_documents` | jsonb | f | liste : `["CV", "COVER_LETTER"]` |
| `distribution_channels` | jsonb | f | liste : `["INTERNAL", "JOB_BOARD"]` |
| `closing_date` | date | f | |
| `status` | varchar(30) | O | Enum `status` |
| `version` | integer | O | défaut 1, ≥ 1 |
| `ahp_matrix` | jsonb | f | objet, voir ci-dessous |
| `weights_validated_by` | uuid | f | FK → `users.id` |
| `weights_validated_at` | timestamptz | f | |
| `created_at`, `updated_at` | timestamptz | O | |

Format de `ahp_matrix`, écrit par le backend :

```json
{"criteria_ids": ["<uuid>", "..."], "matrix": [[1, 3], [0.333333, 1]],
 "weights": {"<uuid>": 0.75, "<uuid>": 0.25}, "lambda_max": 2.0,
 "consistency_index": 0.0, "consistency_ratio": 0.0,
 "set_by": "<uuid>", "computed_at": "2026-12-21T10:00:00+00:00"}
```

### 3.6 `job_criteria` — critères d'évaluation d'une offre

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `id` | uuid | O | PK |
| `job_posting_id` | uuid | O | FK → `job_postings.id` |
| `requirement_id` | uuid | f | FK → **`job_skills.id`** (malgré son nom) ; NULL pour un critère ajouté à la main |
| `category` | varchar(255) | f | texte libre |
| `value` | text | O | |
| `synonyms` | jsonb | f | liste de textes |
| `is_mandatory` | boolean | O | défaut `false` |
| `weight` | numeric | f | entre 0 et 1 ; NULL tant que l'AHP n'est pas calculé |
| `minimum_level` | varchar(255) | f | |
| `min_score` | smallint | f | entre 1 et 5 |
| `created_at`, `updated_at` | timestamptz | O | |

> ⚠️ Le backend **supprime** des critères (`DELETE`), uniquement avant que des notes aient été données.

### 3.7 `candidates` — fiches candidats

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `id` | uuid | O | PK |
| `first_name`, `last_name` | varchar(255) | O | |
| `email` | varchar(320) | O | **pas** UNIQUE (voir 4.3) ; index sur `lower(email)` |
| `phone_number` | varchar(30) | f | |
| `created_at`, `updated_at` | timestamptz | O | |

### 3.8 `documents` — fichiers des candidats

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `id` | uuid | O | PK |
| `candidate_id` | uuid | O | FK → `candidates.id` |
| `application_id` | uuid | f | FK → `applications.id` (**à créer après** `applications`, voir 4.2) |
| `document_type` | varchar(30) | O | Enum `document_type` |
| `file_name` | varchar(255) | O | |
| `storage_provider` | varchar(50) | O | `local` aujourd'hui |
| `storage_bucket` | varchar(255) | f | NULL en stockage local |
| `storage_key` | text | O | chemin du fichier (≈ 230 caractères) |
| `mime_type` | varchar(100) | f | jusqu'à 71 caractères (`.docx`) |
| `file_size` | bigint | f | en octets, ≥ 0 |
| `created_at` | timestamptz | O | |

### 3.9 `applications` — candidatures

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `id` | uuid | O | PK |
| `candidate_id` | uuid | O | FK → `candidates.id` |
| `job_posting_id` | uuid | O | FK → `job_postings.id` |
| `cv_id` | uuid | f | FK → `documents.id` |
| `status` | varchar(30) | O | Enum `status` |
| `applied_at`, `created_at`, `updated_at` | timestamptz | O | |
| | | | **UNIQUE (`candidate_id`, `job_posting_id`)** |

### 3.10 `application_match_assessments` — scores de l'IA

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `id` | uuid | O | PK |
| `application_id` | uuid | O | FK → `applications.id` |
| `score` | numeric | O | entre 0 et 100 |
| `scoring_version` | varchar(255) | O | |
| `criteria_snapshot` | jsonb | f | liste d'objets (critères figés au moment du calcul) |
| `explanation` | jsonb | f | objet ou liste, format libre choisi par l'équipe IA |
| `created_at` | timestamptz | O | |

> Plusieurs scores par candidature sont normaux : c'est un historique, rien n'est écrasé.

### 3.11 `interviews` — entretiens

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `id` | uuid | O | PK |
| `application_id` | uuid | O | FK → `applications.id` |
| `scheduled_at` | timestamptz | O | |
| `location` | varchar(255) | f | |
| `status` | varchar(30) | O | Enum `status` |
| `notes` | text | f | le backend y ajoute aussi les demandes de report |
| `created_at`, `updated_at` | timestamptz | O | |

### 3.12 `interview_evaluators` — évaluateurs affectés à un entretien

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `interview_id` | uuid | O | FK → `interviews.id` |
| `evaluator_id` | uuid | O | FK → `users.id` |
| | | | **PK (`interview_id`, `evaluator_id`)** |

> ⚠️ Le backend **supprime** des lignes de cette table (`DELETE`), lorsqu'un évaluateur se désiste.

### 3.13 `evaluations` — rapports d'évaluation

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `id` | uuid | O | PK |
| `interview_id` | uuid | O | FK → `interviews.id` |
| `evaluator_id` | uuid | O | FK → `users.id` |
| `overall_score` | numeric | f | entre 1 et 5 |
| `recommendation` | varchar(30) | f | Enum `recommendation` |
| `comments` | text | f | |
| `submitted_at` | timestamptz | f | NULL = brouillon |
| `created_at`, `updated_at` | timestamptz | O | |
| | | | **UNIQUE (`interview_id`, `evaluator_id`)** ; une évaluation soumise a forcément une note et une recommandation |

### 3.14 `criterion_scores` — notes par critère

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `id` | uuid | O | PK |
| `application_id` | uuid | O | FK → `applications.id` |
| `criterion_id` | uuid | O | FK → `job_criteria.id` |
| `author_id` | uuid | O | FK → `users.id` (évaluateur ou manager) |
| `score` | smallint | O | entre 1 et 5 |
| `comment` | text | f | |
| `created_at` | timestamptz | O | |
| | | | **UNIQUE (`application_id`, `criterion_id`, `author_id`)** |

### 3.15 `decisions` — décisions finales

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `id` | uuid | O | PK |
| `application_id` | uuid | O | FK → `applications.id` |
| `decided_by` | uuid | O | FK → `users.id` (DRH) |
| `decision` | varchar(30) | O | Enum `decision` |
| `reason` | text | f | |
| `decided_at` | timestamptz | O | |
| `manager_approved_by` | uuid | f | FK → `users.id` |
| `manager_approved_at` | timestamptz | f | `manager_approved_by` et `manager_approved_at` sont remplis **ensemble** |

### 3.16 `audit_logs` — journal d'audit

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `id` | uuid | O | PK |
| `user_id` | uuid | f | FK → `users.id` |
| `action` | varchar(100) | O | pas de CHECK |
| `entity_type` | varchar(50) | O | pas de CHECK |
| `entity_id` | uuid | f | |
| `details` | jsonb | f | objet libre |
| `created_at` | timestamptz | O | |

> C'est la table qui grossit le plus vite (une ligne par action, environ 200 pour un petit jeu de démo).

### 3.17 `employees` — candidats recrutés

| Colonne | Type | O/f | Règle |
|---|---|---|---|
| `id` | uuid | O | PK |
| `candidate_id` | uuid | O | FK → `candidates.id`, **UNIQUE** |
| `application_id` | uuid | f | FK → `applications.id`, **UNIQUE** |
| `employee_number` | varchar(20) | O | **UNIQUE**, format `EMP-2026-1A2B3C` (15 caractères) |
| `department`, `job_title` | varchar(255) | f | |
| `hire_date` | date | f | |
| `employment_status` | varchar(30) | O | Enum `employment_status` |
| `created_at`, `updated_at` | timestamptz | O | |

---

## 4. Contraintes importantes

### 4.1 Contraintes d'unicité : à ne pas oublier

Le backend vérifie déjà les doublons, mais sans verrou. **Seule la base peut empêcher un doublon quand deux requêtes arrivent en même temps.**

| Contrainte | Empêche |
|---|---|
| `uq_users_email` | deux comptes avec le même email |
| `uq_applications_candidate_posting` | deux candidatures du même candidat sur la même offre |
| `uq_evaluations_interview_evaluator` | deux rapports du même évaluateur pour un entretien |
| `uq_criterion_scores` | deux notes du même auteur sur le même critère |
| PK `interview_evaluators` | affecter deux fois le même évaluateur |
| `uq_employees_candidate`, `uq_employees_application`, `uq_employees_number` | deux profils employé pour la même personne ou le même numéro |

### 4.2 La référence circulaire entre `documents` et `applications`

`documents.application_id` pointe vers `applications`, et `applications.cv_id` pointe vers `documents`. Impossible de créer les deux FK d'un coup. Il faut donc :

1. créer `documents` **sans** la FK `application_id` ;
2. créer `applications` (avec sa FK `cv_id` vers `documents`) ;
3. ajouter ensuite la FK avec `ALTER TABLE documents ADD CONSTRAINT fk_documents_application …`.

### 4.3 Le lien entre un compte et une fiche candidat

L'ERD n'a **pas** de colonne qui relie `users` et `candidates`. Le backend rattache un compte CANDIDATE ou EMPLOYEE aux fiches candidat **qui ont le même email**, sans tenir compte des majuscules. Conséquences pour la base :

- **pas** de contrainte UNIQUE sur `candidates.email` : une même personne peut avoir plusieurs fiches ;
- un **index sur `lower(candidates.email)`** est nécessaire, car c'est la recherche la plus fréquente pour les espaces candidat et employé ;
- `users.email` reste UNIQUE et en minuscules.

### 4.4 Suppressions

Le backend ne supprime des lignes que dans **3 tables** : `job_skills`, `job_criteria` et `interview_evaluators`. Il ne supprime **jamais** d'utilisateur, de candidat, de candidature ou d'offre. Ne mettez donc pas de `ON DELETE CASCADE` sur les autres FK : une suppression manuelle doit rester bloquée si des données dépendantes existent.

---

## 5. Index

PostgreSQL ne crée **pas** automatiquement d'index sur les clés étrangères. Ceux-ci correspondent aux filtres réellement utilisés par l'API :

| Index | Sert à |
|---|---|
| `recruitment_requests (manager_id)`, `(status)`, `(structure_id)` | listes des demandes par manager, par statut |
| `job_skills (recruitment_request_id)` | compétences d'une demande |
| `job_postings (recruitment_request_id)`, `(status)` | offres d'une demande, offres publiées |
| `job_criteria (job_posting_id)` | critères d'une offre |
| `lower(candidates.email)` | rattachement compte ↔ candidat (4.3) |
| `documents (candidate_id)`, `(application_id)` | documents d'un candidat |
| `applications (job_posting_id, status)`, `(candidate_id)` | candidatures d'une offre, filtre par statut |
| `application_match_assessments (application_id, created_at DESC)` | dernier score IA, classement |
| `interviews (application_id)`, `(scheduled_at)` | entretiens d'une candidature, calendrier |
| `interview_evaluators (evaluator_id)` | dossiers visibles par un évaluateur |
| `evaluations (evaluator_id)` | évaluations d'un évaluateur |
| `criterion_scores (criterion_id)`, `(author_id)` | notes |
| `decisions (application_id)` | décisions d'une candidature |
| `audit_logs (entity_type, entity_id)`, `(user_id)`, `(created_at DESC)` | consultation du journal |
| `structures (parent_structure_id)` | enfants d'une structure |

---

## 6. Script SQL complet

À exécuter **une seule fois, sur une base vide**, en une transaction : si une seule commande échoue, rien n'est créé.

```bash
psql -U <admin> -d doxa_dev -v ON_ERROR_STOP=1 --single-transaction -f doxa_schema.sql
```

```sql
-- =====================================================================
-- DOXA — Schéma PostgreSQL (ERD « Updated ERD (with AHP) » du 2026-12-21)
-- Compatible avec le backend FastAPI (app/db/models.py, app/core/enums.py).
-- PostgreSQL 13+ (gen_random_uuid() intégré).
-- =====================================================================

-- ---------------------------------------------------------------- users
CREATE TABLE users (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    first_name      varchar(255) NOT NULL,
    last_name       varchar(255) NOT NULL,
    email           varchar(320) NOT NULL,
    password_hash   text NOT NULL,
    role            varchar(30)  NOT NULL,
    is_active       boolean      NOT NULL DEFAULT true,
    created_at      timestamptz  NOT NULL DEFAULT now(),
    updated_at      timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT ck_users_email_lowercase CHECK (email = lower(email)),
    CONSTRAINT ck_users_role CHECK (role IN ('MANAGER','HR','RECRUITER','INTERNAL_EVALUATOR',
                                             'OPERATIONAL_EVALUATOR','CANDIDATE','EMPLOYEE'))
);

-- ----------------------------------------------------------- structures
CREATE TABLE structures (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name                varchar(255) NOT NULL,
    description         text,
    parent_structure_id uuid,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT fk_structures_parent FOREIGN KEY (parent_structure_id) REFERENCES structures(id),
    CONSTRAINT ck_structures_not_own_parent CHECK (parent_structure_id IS NULL OR parent_structure_id <> id)
);

-- ------------------------------------------------- recruitment_requests
CREATE TABLE recruitment_requests (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    structure_id        uuid NOT NULL,
    manager_id          uuid NOT NULL,
    title               varchar(255) NOT NULL,
    reason              varchar(30),
    number_of_positions integer NOT NULL,
    responsibilities    text,
    contract_type       varchar(30),
    desired_start_date  date,
    urgency             varchar(30),
    status              varchar(30) NOT NULL,
    hr_comment          text,
    decided_by          uuid,
    decision_date       timestamptz,
    need_summary        text,
    missions            jsonb,
    experience_level    varchar(255),
    required_education  varchar(255),
    team_context        text,
    constraints         text,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT fk_requests_structure  FOREIGN KEY (structure_id) REFERENCES structures(id),
    CONSTRAINT fk_requests_manager    FOREIGN KEY (manager_id)   REFERENCES users(id),
    CONSTRAINT fk_requests_decided_by FOREIGN KEY (decided_by)   REFERENCES users(id),
    CONSTRAINT ck_requests_positions  CHECK (number_of_positions BETWEEN 1 AND 1000),
    CONSTRAINT ck_requests_reason     CHECK (reason IN ('DEPARTURE','NEW_POSITION','ACTIVITY_INCREASE','OTHER')),
    CONSTRAINT ck_requests_contract   CHECK (contract_type IN ('CDI','CDD','INTERNSHIP','FREELANCE')),
    CONSTRAINT ck_requests_urgency    CHECK (urgency IN ('LOW','NORMAL','HIGH','CRITICAL')),
    CONSTRAINT ck_requests_status     CHECK (status IN ('DRAFT','SUBMITTED','NEEDS_CLARIFICATION',
                                                        'APPROVED','REJECTED','CANCELLED')),
    CONSTRAINT ck_requests_missions_array CHECK (missions IS NULL OR jsonb_typeof(missions) IN ('array','null'))
);

-- ------------------------------------------------------------ job_skills
CREATE TABLE job_skills (
    id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    recruitment_request_id  uuid NOT NULL,
    name                    varchar(255) NOT NULL,
    family                  varchar(30)  NOT NULL,
    category                varchar(30)  NOT NULL,
    required_level          varchar(255),
    needed_day_one          boolean NOT NULL DEFAULT false,
    learnable_after_hiring  boolean NOT NULL DEFAULT false,
    learning_time           varchar(255),
    internal_training       boolean NOT NULL DEFAULT false,
    justification           text,
    CONSTRAINT fk_job_skills_request FOREIGN KEY (recruitment_request_id)
        REFERENCES recruitment_requests(id) ON DELETE CASCADE,
    CONSTRAINT ck_job_skills_family   CHECK (family IN ('TECHNICAL','BEHAVIORAL')),
    CONSTRAINT ck_job_skills_category CHECK (category IN ('MUST_HAVE','NICE_TO_HAVE'))
);

-- ---------------------------------------------------------- job_postings
CREATE TABLE job_postings (
    id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    recruitment_request_id  uuid NOT NULL,
    created_by              uuid NOT NULL,
    approved_by             uuid,
    title                   varchar(255) NOT NULL,
    description             text,
    responsibilities        text,
    location                varchar(255),
    contract_type           varchar(30),
    required_documents      jsonb,
    distribution_channels   jsonb,
    closing_date            date,
    status                  varchar(30) NOT NULL,
    version                 integer NOT NULL DEFAULT 1,
    ahp_matrix              jsonb,
    weights_validated_by    uuid,
    weights_validated_at    timestamptz,
    created_at              timestamptz NOT NULL DEFAULT now(),
    updated_at              timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT fk_postings_request      FOREIGN KEY (recruitment_request_id) REFERENCES recruitment_requests(id),
    CONSTRAINT fk_postings_created_by   FOREIGN KEY (created_by)           REFERENCES users(id),
    CONSTRAINT fk_postings_approved_by  FOREIGN KEY (approved_by)          REFERENCES users(id),
    CONSTRAINT fk_postings_weights_by   FOREIGN KEY (weights_validated_by) REFERENCES users(id),
    CONSTRAINT ck_postings_contract CHECK (contract_type IN ('CDI','CDD','INTERNSHIP','FREELANCE')),
    CONSTRAINT ck_postings_status   CHECK (status IN ('DRAFT','PENDING_APPROVAL','PUBLISHED','CLOSED','CANCELLED')),
    CONSTRAINT ck_postings_version  CHECK (version >= 1),
    CONSTRAINT ck_postings_required_documents_array
        CHECK (required_documents IS NULL OR jsonb_typeof(required_documents) IN ('array','null')),
    CONSTRAINT ck_postings_channels_array
        CHECK (distribution_channels IS NULL OR jsonb_typeof(distribution_channels) IN ('array','null')),
    CONSTRAINT ck_postings_ahp_object CHECK (ahp_matrix IS NULL OR jsonb_typeof(ahp_matrix) IN ('object','null'))
);

-- ---------------------------------------------------------- job_criteria
CREATE TABLE job_criteria (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    job_posting_id  uuid NOT NULL,
    requirement_id  uuid,
    category        varchar(255),
    value           text NOT NULL,
    synonyms        jsonb,
    is_mandatory    boolean NOT NULL DEFAULT false,
    weight          numeric,
    minimum_level   varchar(255),
    min_score       smallint,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT fk_criteria_posting FOREIGN KEY (job_posting_id) REFERENCES job_postings(id),
    CONSTRAINT fk_criteria_skill   FOREIGN KEY (requirement_id) REFERENCES job_skills(id),
    CONSTRAINT ck_criteria_weight    CHECK (weight IS NULL OR (weight >= 0 AND weight <= 1)),
    CONSTRAINT ck_criteria_min_score CHECK (min_score IS NULL OR min_score BETWEEN 1 AND 5),
    CONSTRAINT ck_criteria_synonyms_array CHECK (synonyms IS NULL OR jsonb_typeof(synonyms) IN ('array','null'))
);

-- ------------------------------------------------------------ candidates
CREATE TABLE candidates (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    first_name    varchar(255) NOT NULL,
    last_name     varchar(255) NOT NULL,
    email         varchar(320) NOT NULL,          -- pas UNIQUE : voir § 4.3
    phone_number  varchar(30),
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------- documents
CREATE TABLE documents (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id      uuid NOT NULL,
    application_id    uuid,                        -- FK ajoutée après applications (§ 4.2)
    document_type     varchar(30)  NOT NULL,
    file_name         varchar(255) NOT NULL,
    storage_provider  varchar(50)  NOT NULL DEFAULT 'local',
    storage_bucket    varchar(255),
    storage_key       text NOT NULL,
    mime_type         varchar(100),
    file_size         bigint,
    created_at        timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT fk_documents_candidate FOREIGN KEY (candidate_id) REFERENCES candidates(id),
    CONSTRAINT ck_documents_type CHECK (document_type IN ('CV','COVER_LETTER','DIPLOMA','OTHER')),
    CONSTRAINT ck_documents_size CHECK (file_size IS NULL OR file_size >= 0)
);

-- ---------------------------------------------------------- applications
CREATE TABLE applications (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id    uuid NOT NULL,
    job_posting_id  uuid NOT NULL,
    cv_id           uuid,
    status          varchar(30) NOT NULL,
    applied_at      timestamptz NOT NULL DEFAULT now(),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT fk_applications_candidate FOREIGN KEY (candidate_id)   REFERENCES candidates(id),
    CONSTRAINT fk_applications_posting   FOREIGN KEY (job_posting_id) REFERENCES job_postings(id),
    CONSTRAINT fk_applications_cv        FOREIGN KEY (cv_id)          REFERENCES documents(id),
    CONSTRAINT uq_applications_candidate_posting UNIQUE (candidate_id, job_posting_id),
    CONSTRAINT ck_applications_status CHECK (status IN ('RECEIVED','SHORTLISTED','REJECTED','IN_EVALUATION',
                                                        'EVALUATED','HIRED','NOT_SELECTED','WITHDRAWN'))
);

-- Référence circulaire documents <-> applications (§ 4.2)
ALTER TABLE documents
    ADD CONSTRAINT fk_documents_application FOREIGN KEY (application_id) REFERENCES applications(id);

-- ----------------------------------------- application_match_assessments
CREATE TABLE application_match_assessments (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id     uuid NOT NULL,
    score              numeric NOT NULL,
    scoring_version    varchar(255) NOT NULL,
    criteria_snapshot  jsonb,
    explanation        jsonb,
    created_at         timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT fk_match_application FOREIGN KEY (application_id) REFERENCES applications(id),
    CONSTRAINT ck_match_score CHECK (score BETWEEN 0 AND 100),
    CONSTRAINT ck_match_snapshot_array
        CHECK (criteria_snapshot IS NULL OR jsonb_typeof(criteria_snapshot) IN ('array','null'))
);

-- ------------------------------------------------------------ interviews
CREATE TABLE interviews (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id  uuid NOT NULL,
    scheduled_at    timestamptz NOT NULL,
    location        varchar(255),
    status          varchar(30) NOT NULL,
    notes           text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT fk_interviews_application FOREIGN KEY (application_id) REFERENCES applications(id),
    CONSTRAINT ck_interviews_status CHECK (status IN ('PROPOSED','CONFIRMED','RESCHEDULE_REQUESTED',
                                                      'COMPLETED','CANCELLED'))
);

-- -------------------------------------------------- interview_evaluators
CREATE TABLE interview_evaluators (
    interview_id  uuid NOT NULL,
    evaluator_id  uuid NOT NULL,
    CONSTRAINT pk_interview_evaluators PRIMARY KEY (interview_id, evaluator_id),
    CONSTRAINT fk_ie_interview FOREIGN KEY (interview_id) REFERENCES interviews(id),
    CONSTRAINT fk_ie_evaluator FOREIGN KEY (evaluator_id) REFERENCES users(id)
);

-- ----------------------------------------------------------- evaluations
CREATE TABLE evaluations (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    interview_id    uuid NOT NULL,
    evaluator_id    uuid NOT NULL,
    overall_score   numeric,
    recommendation  varchar(30),
    comments        text,
    submitted_at    timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT fk_evaluations_interview FOREIGN KEY (interview_id) REFERENCES interviews(id),
    CONSTRAINT fk_evaluations_evaluator FOREIGN KEY (evaluator_id) REFERENCES users(id),
    CONSTRAINT uq_evaluations_interview_evaluator UNIQUE (interview_id, evaluator_id),
    CONSTRAINT ck_evaluations_score CHECK (overall_score IS NULL OR overall_score BETWEEN 1 AND 5),
    CONSTRAINT ck_evaluations_recommendation
        CHECK (recommendation IN ('RECOMMENDED','RECOMMENDED_WITH_RESERVATIONS','NOT_RECOMMENDED')),
    CONSTRAINT ck_evaluations_submitted_complete
        CHECK (submitted_at IS NULL OR (overall_score IS NOT NULL AND recommendation IS NOT NULL))
);

-- ------------------------------------------------------ criterion_scores
CREATE TABLE criterion_scores (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id  uuid NOT NULL,
    criterion_id    uuid NOT NULL,
    author_id       uuid NOT NULL,
    score           smallint NOT NULL,
    comment         text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT fk_scores_application FOREIGN KEY (application_id) REFERENCES applications(id),
    CONSTRAINT fk_scores_criterion   FOREIGN KEY (criterion_id)   REFERENCES job_criteria(id),
    CONSTRAINT fk_scores_author      FOREIGN KEY (author_id)      REFERENCES users(id),
    CONSTRAINT uq_criterion_scores UNIQUE (application_id, criterion_id, author_id),
    CONSTRAINT ck_scores_range CHECK (score BETWEEN 1 AND 5)
);

-- ------------------------------------------------------------- decisions
CREATE TABLE decisions (
    id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id       uuid NOT NULL,
    decided_by           uuid NOT NULL,
    decision             varchar(30) NOT NULL,
    reason               text,
    decided_at           timestamptz NOT NULL DEFAULT now(),
    manager_approved_by  uuid,
    manager_approved_at  timestamptz,
    CONSTRAINT fk_decisions_application FOREIGN KEY (application_id)      REFERENCES applications(id),
    CONSTRAINT fk_decisions_decided_by  FOREIGN KEY (decided_by)          REFERENCES users(id),
    CONSTRAINT fk_decisions_approved_by FOREIGN KEY (manager_approved_by) REFERENCES users(id),
    CONSTRAINT ck_decisions_type CHECK (decision IN ('HIRE','REJECT','NO_HIRE')),
    CONSTRAINT ck_decisions_approval_pair
        CHECK ((manager_approved_by IS NULL) = (manager_approved_at IS NULL))
);

-- ------------------------------------------------------------ audit_logs
CREATE TABLE audit_logs (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id      uuid,
    action       varchar(100) NOT NULL,              -- pas de CHECK (valeurs ouvertes)
    entity_type  varchar(50)  NOT NULL,
    entity_id    uuid,
    details      jsonb,
    created_at   timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES users(id)
);

-- ------------------------------------------------------------- employees
CREATE TABLE employees (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id       uuid NOT NULL,
    application_id     uuid,
    employee_number    varchar(20) NOT NULL,
    department         varchar(255),
    job_title          varchar(255),
    hire_date          date,
    employment_status  varchar(30) NOT NULL,
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT fk_employees_candidate   FOREIGN KEY (candidate_id)   REFERENCES candidates(id),
    CONSTRAINT fk_employees_application FOREIGN KEY (application_id) REFERENCES applications(id),
    CONSTRAINT uq_employees_candidate   UNIQUE (candidate_id),
    CONSTRAINT uq_employees_application UNIQUE (application_id),
    CONSTRAINT uq_employees_number      UNIQUE (employee_number),
    CONSTRAINT ck_employees_status CHECK (employment_status IN ('ACTIVE','ON_PROBATION','TERMINATED'))
);

-- ================================================================ index
CREATE INDEX ix_structures_parent          ON structures (parent_structure_id);
CREATE INDEX ix_requests_manager           ON recruitment_requests (manager_id);
CREATE INDEX ix_requests_status            ON recruitment_requests (status);
CREATE INDEX ix_requests_structure         ON recruitment_requests (structure_id);
CREATE INDEX ix_job_skills_request         ON job_skills (recruitment_request_id);
CREATE INDEX ix_postings_request           ON job_postings (recruitment_request_id);
CREATE INDEX ix_postings_status            ON job_postings (status);
CREATE INDEX ix_criteria_posting           ON job_criteria (job_posting_id);
CREATE INDEX ix_criteria_skill             ON job_criteria (requirement_id);
CREATE INDEX ix_candidates_email_lower     ON candidates (lower(email));
CREATE INDEX ix_documents_candidate        ON documents (candidate_id);
CREATE INDEX ix_documents_application      ON documents (application_id);
CREATE INDEX ix_applications_posting       ON applications (job_posting_id, status);
CREATE INDEX ix_applications_candidate     ON applications (candidate_id);
CREATE INDEX ix_match_application_date     ON application_match_assessments (application_id, created_at DESC);
CREATE INDEX ix_interviews_application     ON interviews (application_id);
CREATE INDEX ix_interviews_scheduled       ON interviews (scheduled_at);
CREATE INDEX ix_ie_evaluator               ON interview_evaluators (evaluator_id);
CREATE INDEX ix_evaluations_evaluator      ON evaluations (evaluator_id);
CREATE INDEX ix_scores_criterion           ON criterion_scores (criterion_id);
CREATE INDEX ix_scores_author              ON criterion_scores (author_id);
CREATE INDEX ix_decisions_application      ON decisions (application_id);
CREATE INDEX ix_audit_entity               ON audit_logs (entity_type, entity_id);
CREATE INDEX ix_audit_user                 ON audit_logs (user_id);
CREATE INDEX ix_audit_created              ON audit_logs (created_at DESC);
CREATE INDEX ix_employees_application      ON employees (application_id);
```

---

## 7. Utilisateur PostgreSQL de l'API

L'API ne doit **pas** se connecter avec un compte administrateur. Créez un utilisateur dédié, qui peut lire et écrire les données mais **pas modifier le schéma** :

```sql
CREATE ROLE doxa_app LOGIN PASSWORD '<mot de passe fort, à mettre dans le .env, jamais dans le code>';
GRANT CONNECT ON DATABASE doxa_dev TO doxa_app;
GRANT USAGE ON SCHEMA public TO doxa_app;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO doxa_app;
GRANT DELETE ON job_skills, job_criteria, interview_evaluators TO doxa_app;   -- les 3 seules suppressions
```

L'API lit sa connexion dans `.env`, sous la forme `DATABASE_URL=postgresql+psycopg://doxa_app:<mot de passe>@<hôte>:5432/doxa_dev`.

**Bases à prévoir** :

| Base | Usage |
|---|---|
| `doxa_dev` | développement et démonstrations |
| `doxa_test` | tests automatiques : son nom **doit** finir par `_test`, car les tests y recréent le schéma |
| base de production | plus tard, avec un mot de passe différent |

---

## 8. Ce qu'il ne faut PAS faire

| ❌ À éviter | Conséquence |
|---|---|
| Renommer une table ou une colonne de l'ERD | Erreur 500 sur toutes les routes qui l'utilisent |
| Mettre des valeurs d'enum en minuscules ou en français (`rh`, `approuvée`) | Écriture refusée (409) et lecture en erreur (500) |
| `varchar(n)` plus court que les longueurs de la section 3 | Insertion refusée (erreur 500) |
| `timestamp` sans fuseau | Heures décalées |
| `numeric(3,2)` pour `weight` | Poids AHP arrondis : leur somme ne fait plus 1 |
| `json` ou `text` au lieu de `jsonb` | Lecture des listes en erreur (500) |
| `serial` ou `bigint` pour les identifiants | Incompatible : le backend envoie des UUID |
| UNIQUE sur `candidates.email` | Une même personne ne peut plus avoir deux fiches (§ 4.3) |
| CHECK `jsonb_typeof(col) = 'array'` sans accepter `'null'` | Création d'offre, de demande ou de score IA refusée (409) |
| CHECK sur `audit_logs.action` ou `entity_type` | Nouvelles actions refusées : toute action métier échouerait |
| Trigger qui modifie un `status` | Workflows imprévisibles |
| Rendre obligatoire une colonne marquée *f* | Création refusée (409) ; par exemple, un brouillon de demande ne pourrait plus être enregistré |
| Donner les droits administrateur à l'API | Risque de sécurité |

---

## 9. Vérifier que la base est compatible

1. **Appliquer le script** de la section 6 sur une base vide.
2. **Brancher l'API** dessus : renseigner `DATABASE_URL` dans `.env`, puis lancer `uvicorn app.main:app --port 8000`. `GET /health` doit renvoyer `{"status":"ok","database":"ok"}`.
3. **Créer les comptes de démo** : `python -m scripts.seed_dev`. Le nom de la base doit contenir `dev` ou `test`.
4. **Rejouer tous les endpoints** : `./scripts/run_bruno.sh`. Le résultat attendu est **194/194 requêtes, 286/286 tests**.
5. *(Facultatif)* **Données de démonstration** : `python -m scripts.seed_demo_data --base-url http://localhost:8000`, puis `python -m scripts.check_demo_data --base-url http://localhost:8000` (résultat attendu : 70/70).

**Vérification faite le 21/12/2026** : le script de la section 6 a été appliqué sur une base PostgreSQL vide et temporaire. Il a créé 17 tables, 26 index et 33 contraintes CHECK. L'API a ensuite été branchée dessus.

| Test | Résultat |
|---|---|
| Application du script (une seule transaction) | ✔ sans erreur |
| `GET /health` | ✔ `{"status":"ok","database":"ok"}` |
| Collection Bruno (91 endpoints) | ✔ 194/194 requêtes, 286/286 tests |
| Données de démonstration (`seed_demo_data`) | ✔ 198 appels à l'API, tous acceptés |
| Vérification de bout en bout (`check_demo_data`) | ✔ 70/70 |
| Erreurs serveur | 0 |

Un premier essai avait échoué : les contraintes sur `jsonb_typeof` n'acceptaient pas la valeur JSON `null` écrite par le backend. Le script ci-dessus intègre la correction (voir la section 1).

---

## 10. Points à confirmer avec l'équipe

| # | Question | Choix actuel du backend |
|---|---|---|
| 1 | Les valeurs d'enum de la section 2 conviennent-elles ? | Proposées par le backend, en MAJUSCULES et en anglais |
| 2 | Lien compte ↔ candidat par email (§ 4.3), ou ajout d'une colonne `user_id` ? | Par email (décision du 21/12/2026) |
| 3 | `job_criteria.category` : texte libre ou enum ? | Texte libre |
| 4 | Faut-il une table de créneaux d'entretien, de stratégie de diffusion ou de compétences des évaluateurs ? | Non pour le MVP : ces fonctionnalités ne sont pas couvertes |
| 5 | Conservation du journal d'audit : purge, archivage ? | Rien n'est supprimé |
| 6 | Sauvegardes de la base et du dossier des fichiers (`STORAGE_DIR`) | À organiser : les CV sont sur disque, pas dans la base |

**Si vous changez quelque chose par rapport à ce document** (nom, type, valeur d'enum, colonne obligatoire), prévenez l'équipe backend : le fichier `app/db/models.py` ou `app/core/enums.py` devra être adapté avant de brancher l'API.
