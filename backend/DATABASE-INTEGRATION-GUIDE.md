# DOXA — Guide d'intégration de la base de données

> **Public** : le coéquipier responsable de PostgreSQL (et l'autre développeur backend).
> **Objectif** : comparer le schéma officiel avec ce que le code backend attend, avant de brancher l'API dessus.
> **Statut au 21/12/2026** : le DDL officiel n'a pas encore été transmis. Le backend tourne et ses tests passent sur une base **locale de test** (`doxa_test`), construite à partir de [tests/schema_from_erd.sql](tests/schema_from_erd.sql). Ce fichier est **une hypothèse de travail, pas le schéma officiel**. **Rien n'est encore intégré avec la base officielle.**

Ce document ne crée, ne modifie et ne supprime aucune table. Il ne lance aucune migration. Le backend non plus : pas d'Alembic, pas de `create_all()`.

Sommaire :

- A. [Ce que le backend attend, table par table](#a-ce-que-le-backend-attend-table-par-table)
- B. [Incompatibilités et risques](#b-incompatibilités-et-risques)
- C. [Questions au coéquipier BD](#c-questions-au-coéquipier-bd)
- D. [Procédure d'intégration](#d-procédure-dintégration)

---

## A. Ce que le backend attend, table par table

### A.1 Comment lire les tableaux

- **Source** : les modèles SQLModel de [app/db/models.py](app/db/models.py) (17 tables, noms exacts de l'ERD « Updated ERD (with AHP) »). Les tableaux ont été générés automatiquement à partir des modèles, sans connexion à une base.
- **« Type attendu »** : le type déclaré par le modèle. `VARCHAR` sans longueur signifie que le backend n'impose pas de longueur au niveau de la colonne. En revanche, il valide les entrées (voir A.3) : une colonne plus courte que la valeur la plus longue acceptée provoquerait une erreur.
- **« Défaut (côté backend) »** : les UUID et les dates sont générés **en Python** au moment de l'insertion. Le backend n'a donc **pas besoin** de `DEFAULT gen_random_uuid()` ni de `DEFAULT now()` ; ces défauts sont sans danger s'ils existent.
- **« NULL ? »** : ce que le modèle accepte. Pour les colonnes que l'ERD ne précisait pas, **c'est une hypothèse**. La liste est en B.3.
- **Enums** : le backend stocke les valeurs en `VARCHAR`, en MAJUSCULES. Elles sont **proposées par le backend et à confirmer** ; voir A.4.
- **Contraintes** : les modèles ne déclarent ni CHECK ni UNIQUE composite. Ces règles vivent dans le code métier, et les contraintes de l'ERD §5 sont reprises dans le schéma de test (voir A.5).

### A.2 Les 17 tables

#### `applications`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `id` | UUID | non | ✔ |  |  | uuid4 (Python) |  |
| `candidate_id` | UUID | non |  | → `candidates.id` |  |  |  |
| `job_posting_id` | UUID | non |  | → `job_postings.id` |  |  |  |
| `cv_id` | UUID | oui |  | → `documents.id` |  |  |  |
| `status` | VARCHAR | non |  |  |  |  | ApplicationStatus |
| `applied_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) ; maj auto |  |

#### `candidates`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `id` | UUID | non | ✔ |  |  | uuid4 (Python) |  |
| `first_name` | VARCHAR | non |  |  |  |  |  |
| `last_name` | VARCHAR | non |  |  |  |  |  |
| `email` | VARCHAR | non |  |  |  |  |  |
| `phone_number` | VARCHAR | oui |  |  |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) ; maj auto |  |

#### `documents`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `id` | UUID | non | ✔ |  |  | uuid4 (Python) |  |
| `candidate_id` | UUID | non |  | → `candidates.id` |  |  |  |
| `application_id` | UUID | oui |  | → `applications.id` |  |  |  |
| `document_type` | VARCHAR | non |  |  |  |  | DocumentType |
| `file_name` | VARCHAR | non |  |  |  |  |  |
| `storage_provider` | VARCHAR | non |  |  |  | 'local' |  |
| `storage_bucket` | VARCHAR | oui |  |  |  |  |  |
| `storage_key` | TEXT | non |  |  |  |  |  |
| `mime_type` | VARCHAR | oui |  |  |  |  |  |
| `file_size` | BIGINT | oui |  |  |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) |  |

#### `structures`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `id` | UUID | non | ✔ |  |  | uuid4 (Python) |  |
| `name` | VARCHAR | non |  |  |  |  |  |
| `description` | TEXT | oui |  |  |  |  |  |
| `parent_structure_id` | UUID | oui |  | → `structures.id` |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) ; maj auto |  |

#### `users`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `id` | UUID | non | ✔ |  |  | uuid4 (Python) |  |
| `first_name` | VARCHAR | non |  |  |  |  |  |
| `last_name` | VARCHAR | non |  |  |  |  |  |
| `email` | VARCHAR | non |  |  | ✔ |  |  |
| `password_hash` | VARCHAR | non |  |  |  |  |  |
| `role` | VARCHAR | non |  |  |  |  | Role |
| `is_active` | BOOLEAN | non |  |  |  | True |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) ; maj auto |  |

#### `application_match_assessments`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `id` | UUID | non | ✔ |  |  | uuid4 (Python) |  |
| `application_id` | UUID | non |  | → `applications.id` |  |  |  |
| `score` | NUMERIC | non |  |  |  |  |  |
| `scoring_version` | VARCHAR | non |  |  |  |  |  |
| `criteria_snapshot` | JSONB | oui |  |  |  |  | JSON |
| `explanation` | JSONB | oui |  |  |  |  | JSON |
| `created_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) |  |

#### `audit_logs`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `id` | UUID | non | ✔ |  |  | uuid4 (Python) |  |
| `user_id` | UUID | oui |  | → `users.id` |  |  |  |
| `action` | VARCHAR | non |  |  |  |  |  |
| `entity_type` | VARCHAR | non |  |  |  |  |  |
| `entity_id` | UUID | oui |  |  |  |  |  |
| `details` | JSONB | oui |  |  |  |  | JSON |
| `created_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) |  |

#### `decisions`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `id` | UUID | non | ✔ |  |  | uuid4 (Python) |  |
| `application_id` | UUID | non |  | → `applications.id` |  |  |  |
| `decided_by` | UUID | non |  | → `users.id` |  |  |  |
| `decision` | VARCHAR | non |  |  |  |  | DecisionType |
| `reason` | TEXT | oui |  |  |  |  | RequestReason |
| `decided_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) |  |
| `manager_approved_by` | UUID | oui |  | → `users.id` |  |  |  |
| `manager_approved_at` | TIMESTAMP WITH TIME ZONE | oui |  |  |  |  |  |

#### `employees`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `id` | UUID | non | ✔ |  |  | uuid4 (Python) |  |
| `candidate_id` | UUID | non |  | → `candidates.id` | ✔ |  |  |
| `application_id` | UUID | oui |  | → `applications.id` | ✔ |  |  |
| `employee_number` | VARCHAR | non |  |  | ✔ |  |  |
| `department` | VARCHAR | oui |  |  |  |  |  |
| `job_title` | VARCHAR | oui |  |  |  |  |  |
| `hire_date` | DATE | oui |  |  |  |  |  |
| `employment_status` | VARCHAR | non |  |  |  |  | EmploymentStatus |
| `created_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) ; maj auto |  |

#### `interviews`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `id` | UUID | non | ✔ |  |  | uuid4 (Python) |  |
| `application_id` | UUID | non |  | → `applications.id` |  |  |  |
| `scheduled_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  |  |  |
| `location` | VARCHAR | oui |  |  |  |  |  |
| `status` | VARCHAR | non |  |  |  |  | InterviewStatus |
| `notes` | TEXT | oui |  |  |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) ; maj auto |  |

#### `recruitment_requests`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `id` | UUID | non | ✔ |  |  | uuid4 (Python) |  |
| `structure_id` | UUID | non |  | → `structures.id` |  |  |  |
| `manager_id` | UUID | non |  | → `users.id` |  |  |  |
| `title` | VARCHAR | non |  |  |  |  |  |
| `reason` | VARCHAR | oui |  |  |  |  | RequestReason |
| `number_of_positions` | INTEGER | non |  |  |  |  |  |
| `responsibilities` | TEXT | oui |  |  |  |  |  |
| `contract_type` | VARCHAR | oui |  |  |  |  | ContractType |
| `desired_start_date` | DATE | oui |  |  |  |  |  |
| `urgency` | VARCHAR | oui |  |  |  |  | Urgency |
| `status` | VARCHAR | non |  |  |  |  | RequestStatus |
| `hr_comment` | TEXT | oui |  |  |  |  |  |
| `decided_by` | UUID | oui |  | → `users.id` |  |  |  |
| `decision_date` | TIMESTAMP WITH TIME ZONE | oui |  |  |  |  |  |
| `need_summary` | TEXT | oui |  |  |  |  |  |
| `missions` | JSONB | oui |  |  |  |  | JSON |
| `experience_level` | VARCHAR | oui |  |  |  |  |  |
| `required_education` | VARCHAR | oui |  |  |  |  |  |
| `team_context` | TEXT | oui |  |  |  |  |  |
| `constraints` | TEXT | oui |  |  |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) ; maj auto |  |

#### `evaluations`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `id` | UUID | non | ✔ |  |  | uuid4 (Python) |  |
| `interview_id` | UUID | non |  | → `interviews.id` |  |  |  |
| `evaluator_id` | UUID | non |  | → `users.id` |  |  |  |
| `overall_score` | NUMERIC | oui |  |  |  |  |  |
| `recommendation` | VARCHAR | oui |  |  |  |  | Recommendation |
| `comments` | TEXT | oui |  |  |  |  |  |
| `submitted_at` | TIMESTAMP WITH TIME ZONE | oui |  |  |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) ; maj auto |  |

#### `interview_evaluators`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `interview_id` | UUID | non | ✔ | → `interviews.id` |  |  |  |
| `evaluator_id` | UUID | non | ✔ | → `users.id` |  |  |  |

#### `job_postings`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `id` | UUID | non | ✔ |  |  | uuid4 (Python) |  |
| `recruitment_request_id` | UUID | non |  | → `recruitment_requests.id` |  |  |  |
| `created_by` | UUID | non |  | → `users.id` |  |  |  |
| `approved_by` | UUID | oui |  | → `users.id` |  |  |  |
| `title` | VARCHAR | non |  |  |  |  |  |
| `description` | TEXT | oui |  |  |  |  |  |
| `responsibilities` | TEXT | oui |  |  |  |  |  |
| `location` | VARCHAR | oui |  |  |  |  |  |
| `contract_type` | VARCHAR | oui |  |  |  |  | ContractType |
| `required_documents` | JSONB | oui |  |  |  |  | JSON |
| `distribution_channels` | JSONB | oui |  |  |  |  | JSON |
| `closing_date` | DATE | oui |  |  |  |  |  |
| `status` | VARCHAR | non |  |  |  |  | JobPostingStatus |
| `version` | INTEGER | non |  |  |  | 1 |  |
| `ahp_matrix` | JSONB | oui |  |  |  |  | JSON |
| `weights_validated_by` | UUID | oui |  | → `users.id` |  |  |  |
| `weights_validated_at` | TIMESTAMP WITH TIME ZONE | oui |  |  |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) ; maj auto |  |

#### `job_skills`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `id` | UUID | non | ✔ |  |  | uuid4 (Python) |  |
| `recruitment_request_id` | UUID | non |  | → `recruitment_requests.id` |  |  |  |
| `name` | VARCHAR | non |  |  |  |  |  |
| `family` | VARCHAR | non |  |  |  |  | SkillFamily |
| `category` | VARCHAR | non |  |  |  |  | SkillCategory |
| `required_level` | VARCHAR | oui |  |  |  |  |  |
| `needed_day_one` | BOOLEAN | non |  |  |  | False |  |
| `learnable_after_hiring` | BOOLEAN | non |  |  |  | False |  |
| `learning_time` | VARCHAR | oui |  |  |  |  |  |
| `internal_training` | BOOLEAN | non |  |  |  | False |  |
| `justification` | TEXT | oui |  |  |  |  |  |

#### `job_criteria`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `id` | UUID | non | ✔ |  |  | uuid4 (Python) |  |
| `job_posting_id` | UUID | non |  | → `job_postings.id` |  |  |  |
| `requirement_id` | UUID | oui |  | → `job_skills.id` |  |  |  |
| `category` | VARCHAR | oui |  |  |  |  | texte libre (≤ 255) ; `from-skills` y recopie la famille TECHNICAL/BEHAVIORAL |
| `value` | TEXT | non |  |  |  |  |  |
| `synonyms` | JSONB | oui |  |  |  |  | JSON |
| `is_mandatory` | BOOLEAN | non |  |  |  | False |  |
| `weight` | NUMERIC | oui |  |  |  |  |  |
| `minimum_level` | VARCHAR | oui |  |  |  |  |  |
| `min_score` | SMALLINT | oui |  |  |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) ; maj auto |  |

#### `criterion_scores`

| Colonne | Type attendu | NULL ? | PK | FK | UNIQUE | Défaut (côté backend) | Enum / forme |
|---|---|---|---|---|---|---|---|
| `id` | UUID | non | ✔ |  |  | uuid4 (Python) |  |
| `application_id` | UUID | non |  | → `applications.id` |  |  |  |
| `criterion_id` | UUID | non |  | → `job_criteria.id` |  |  |  |
| `author_id` | UUID | non |  | → `users.id` |  |  |  |
| `score` | SMALLINT | non |  |  |  |  |  |
| `comment` | TEXT | oui |  |  |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | non |  |  |  | now UTC (Python) |  |

### A.3 Longueurs minimales nécessaires pour les colonnes texte

Si le schéma officiel utilise `VARCHAR(n)`, `n` doit être au moins égal à la valeur ci-dessous. Sinon, l'insertion échoue et l'API renvoie une erreur.

| Colonne(s) | Longueur minimale | Pourquoi |
|---|---|---|
| `users.password_hash` | **97** (TEXT conseillé) | Le hash Argon2id fait 97 caractères. |
| `users.role` | **21** | `OPERATIONAL_EVALUATOR` |
| `evaluations.recommendation` | **29** | `RECOMMENDED_WITH_RESERVATIONS` |
| `interviews.status` | **20** | `RESCHEDULE_REQUESTED` |
| contenu JSON de `job_postings.distribution_channels` | — (JSONB) | `PROFESSIONAL_NETWORK` (20) |
| `recruitment_requests.status` | **19** | `NEEDS_CLARIFICATION` |
| `recruitment_requests.reason` | **17** | `ACTIVITY_INCREASE` |
| `job_postings.status` | **16** | `PENDING_APPROVAL` |
| `applications.status` | **13** | `IN_EVALUATION`, `NOT_SELECTED` |
| `documents.document_type`, `employees.employment_status`, `job_skills.category` | **12** | `COVER_LETTER`, `ON_PROBATION`, `NICE_TO_HAVE` |
| `audit_logs.action` | **39** | `recruitment_request.needs_clarification` |
| `audit_logs.entity_type` | **19** | `recruitment_request` |
| `employees.employee_number` | **15** | Format `EMP-2026-1A2B3C` |
| `documents.file_name` | **150** | Nom nettoyé, tronqué à 150 caractères |
| Champs courts (noms, titres, emails, `job_criteria.value`, `category`, `scoring_version`…) | **255** | Type `ShortStr` des schémas Pydantic |
| `candidates.phone_number` | **30** | Validation Pydantic |
| `documents.storage_key` | TEXT conseillé | `candidates/{uuid}/{uuid}_{nom}` ≈ 230 caractères |
| `documents.mime_type` | **71** | `application/vnd.openxmlformats-officedocument.wordprocessingml.document` (.docx) |
| `documents.storage_provider` | **5** | `local` |

### A.4 Valeurs d'enum proposées par le backend (à confirmer)

Définies dans [app/core/enums.py](app/core/enums.py). Le CDC et l'ERD ne fixaient pas ces valeurs ; **le backend les a proposées**.

| Enum | Colonne(s) | Valeurs |
|---|---|---|
| Role | `users.role` | MANAGER, HR, RECRUITER, INTERNAL_EVALUATOR, OPERATIONAL_EVALUATOR, CANDIDATE, EMPLOYEE |
| SkillFamily | `job_skills.family` | TECHNICAL, BEHAVIORAL |
| SkillCategory | `job_skills.category` | MUST_HAVE, NICE_TO_HAVE |
| RequestReason | `recruitment_requests.reason` | DEPARTURE, NEW_POSITION, ACTIVITY_INCREASE, OTHER |
| Urgency | `recruitment_requests.urgency` | LOW, NORMAL, HIGH, CRITICAL |
| ContractType | `recruitment_requests.contract_type` | CDI, CDD, INTERNSHIP, FREELANCE |
| RequestStatus | `recruitment_requests.status` | DRAFT, SUBMITTED, NEEDS_CLARIFICATION, APPROVED, REJECTED, CANCELLED |
| JobPostingStatus | `job_postings.status` | DRAFT, PENDING_APPROVAL, PUBLISHED, CLOSED, CANCELLED |
| DistributionChannel | éléments de `job_postings.distribution_channels` (JSONB) | INTERNAL, JOB_BOARD, PROFESSIONAL_NETWORK, RECRUITMENT_AGENCY |
| ApplicationStatus | `applications.status` | RECEIVED, SHORTLISTED, REJECTED, IN_EVALUATION, EVALUATED, HIRED, NOT_SELECTED, WITHDRAWN |
| InterviewStatus | `interviews.status` | PROPOSED, CONFIRMED, RESCHEDULE_REQUESTED, COMPLETED, CANCELLED |
| Recommendation | `evaluations.recommendation` | RECOMMENDED, RECOMMENDED_WITH_RESERVATIONS, NOT_RECOMMENDED |
| DecisionType | `decisions.decision` | HIRE, REJECT, NO_HIRE |
| DocumentType | `documents.document_type` | CV, COVER_LETTER, DIPLOMA, OTHER |
| EmploymentStatus | `employees.employment_status` | ACTIVE, ON_PROBATION, TERMINATED |

Les valeurs de l'audit ne sont pas des enums. Elles sont écrites par le code :

- `audit_logs.entity_type` : user, structure, recruitment_request, job_posting, candidate, document, application, interview, evaluation, employee ;
- `audit_logs.action` : du type `entité.verbe`, par exemple `application.shortlisted` ou `job_posting.approved`. **N'ajoutez pas de CHECK sur ces deux colonnes.**

### A.5 Contraintes : ERD §5, schéma de test et code

| Règle | ERD §5 / schéma de test | Où le backend la vérifie | Si la base ne l'a pas |
|---|---|---|---|
| `users.email` unique | UNIQUE | `users/service.py` → 409 `EMAIL_ALREADY_USED` | Doublons possibles si deux requêtes arrivent en même temps. |
| Une seule candidature par candidat et par offre | UNIQUE (`candidate_id`, `job_posting_id`) | `applications/service.py` → 409 `DUPLICATE_APPLICATION` | Idem (pas de verrou côté code). |
| Un seul rapport par évaluateur et par entretien | UNIQUE (`interview_id`, `evaluator_id`) | `evaluations/service.py` → 409 `DUPLICATE_EVALUATION` | Idem. |
| Un seul score par critère, par auteur et par candidature | UNIQUE (`application_id`, `criterion_id`, `author_id`) | `evaluations/service.py` → 409 | Idem. |
| Affectation d'un évaluateur | PK (`interview_id`, `evaluator_id`) | `interviews/service.py` → 409 `EVALUATOR_ALREADY_ASSIGNED` | Idem. |
| `employees.candidate_id`, `employees.application_id`, `employees.employee_number` uniques | UNIQUE | `decisions/service.py` → 409 `EMPLOYEE_ALREADY_EXISTS` | Idem. |
| `criterion_scores.score` compris entre 1 et 5 | CHECK | Pydantic → 422 | Aucun risque via l'API. |
| `job_criteria.min_score` compris entre 1 et 5, `weight` entre 0 et 1 | CHECK | Pydantic, calcul AHP | Aucun risque via l'API. |
| `role`, `family`, `category` dans la liste | CHECK (dans le schéma de test) | Pydantic (enums) → 422 | Aucun risque via l'API. |
| **Ajouts du schéma de test, absents de l'ERD** : `number_of_positions >= 1`, `ON DELETE CASCADE` sur `job_skills`, `DEFAULT now()`, `email = lower(email)` | Schéma de test seulement | Pydantic (`ge=1`) ; emails mis en minuscules par le code | Aucun : le backend n'en dépend pas. |

Quand la base rejette une écriture à cause d'une contrainte, l'API renvoie **409 `CONSTRAINT_VIOLATION`** avec le nom de la contrainte. Pour que ces messages soient lisibles, donnez des noms explicites à vos contraintes, comme `uq_applications_candidate_posting`.

### A.6 Formes JSON attendues dans les colonnes JSONB

| Colonne | Forme attendue | Si la forme est différente |
|---|---|---|
| `recruitment_requests.missions` | `["texte", …]` ou `null` | Erreur 500 à la lecture (le schéma de réponse impose `list[str]`). |
| `job_postings.required_documents` | `["CV", "COVER_LETTER", …]` ou `null` | Idem. |
| `job_postings.distribution_channels` | `["INTERNAL", "JOB_BOARD", …]` ou `null` | Idem. |
| `job_criteria.synonyms` | `["texte", …]` ou `null` | Idem. |
| `job_postings.ahp_matrix` | `{"criteria_ids":[…], "matrix":[[…]], "weights":{"<uuid>":0.4,…}, "lambda_max":…, "consistency_index":…, "consistency_ratio":…, "set_by":"<uuid>", "computed_at":"<iso>"}` | `GET /job-postings/{id}/ahp` échoue. |
| `application_match_assessments.criteria_snapshot` | `[{"criterion_id","value","category","synonyms","is_mandatory","weight","minimum_level","min_score"}, …]` | Rempli par le backend ou par l'IA. |
| `application_match_assessments.explanation` | objet ou liste, au choix de l'équipe IA | — |
| `audit_logs.details` | objet libre | — |

**Recommandation** : utilisez `jsonb` plutôt que `json` ou `text`. Le backend envoie et relit du JSONB ; avec `text`, les lectures renverraient des chaînes au lieu de listes et provoqueraient des erreurs 500.

---

## B. Incompatibilités et risques

### B.1 Ce qui casse si la base est différente

| Écart côté base | Conséquence côté API |
|---|---|
| Une table ou une colonne porte un autre nom. | Erreur 500 (`UndefinedColumn` ou `UndefinedTable`) sur toutes les routes qui l'utilisent. |
| `VARCHAR(n)` plus court que les valeurs de A.3. | Erreur 500 (`StringDataRightTruncation`) à l'insertion. |
| Valeur d'enum différente, par exemple `Hr` ou `rh` au lieu de `HR`. | **En écriture** : 409 `CONSTRAINT_VIOLATION` si un CHECK la rejette. **En lecture** : erreur 500 dès qu'une ligne contient une valeur inconnue du backend. |
| `timestamp` sans fuseau horaire au lieu de `timestamptz`. | Le backend écrit des dates en UTC avec fuseau : risque de décalage horaire et de comparaisons faussées (par exemple pour `scheduled_at` ou `desired_start_date`). |
| `numeric(3,2)` pour `job_criteria.weight`. | Les poids AHP ont 6 décimales et leur somme vaut exactement 1. Arrondis à 2 décimales, leur somme ne vaudrait plus 1 et les scores pondérés seraient faux. |
| `score` (matching) en `integer`. | Le score de l'IA est décimal (par exemple 82.5) : il serait tronqué. |
| UUID générés par la base avec un autre type, comme `serial` ou `bigint`. | Incompatible : le backend génère et attend des **UUID**. |
| Colonne `NOT NULL` alors que le modèle l'accepte nulle (voir B.3). | 409 `CONSTRAINT_VIOLATION` à la création. |
| Colonne nullable alors que le modèle l'attend renseignée. | Sans effet à l'écriture ; erreur 500 à la lecture si un `NULL` apparaît (par exemple une ligne insérée à la main). |
| La FK circulaire `documents.application_id` ↔ `applications.cv_id` est absente. | Aucun bug, mais l'intégrité n'est plus garantie. |
| DELETE interdit (droits ou trigger) sur `job_skills`, `job_criteria` ou `interview_evaluators`. | Les routes de suppression correspondantes échouent. Ce sont les **3 seules** tables où le backend supprime des lignes. |
| Trigger qui modifie `updated_at` ou `status`. | Sans danger pour `updated_at`. Pour `status` : comportement imprévisible, à éviter. |

### B.2 Écarts entre les documents (signalés, non tranchés)

| # | Écart | Choix provisoire du backend | Qui tranche |
|---|---|---|---|
| 1 | Le prompt d'implémentation annonçait **16 tables**, l'ERD en contient **17**. | Le backend suit l'ERD (17 tables). | Équipe BD |
| 2 | `job_criteria.requirement_id` est une FK vers **`job_skills`** : le nom de la colonne est trompeur. | Nom de l'ERD conservé. | Équipe BD |
| 3 | Le CDC prévoit une **stratégie de diffusion**, mais l'ERD n'a pas de table dédiée. | Stockée dans `job_postings.distribution_channels` (JSONB). | Équipe BD et produit |
| 4 | Le CDC prévoit des **créneaux et reports d'entretien**, mais l'ERD n'a pas de table de créneaux. | Le motif de report est stocké dans `interviews.notes`, avec le statut `RESCHEDULE_REQUESTED`. | Équipe BD |
| 5 | Le **motif de présélection ou de rejet** n'a pas de colonne dans l'ERD. | Il est conservé dans `audit_logs.details`. | Équipe BD |
| 6 | La sollicitation de l'**avis du manager** par le recruteur n'a ni table ni colonne. | Non tracée. | Équipe BD et produit |
| 7 | Le CDC décrit **6 espaces utilisateurs**, l'ERD ajoute le rôle `EMPLOYEE`. | 7 rôles (ERD). | Produit |
| 8 | **Compétences et disponibilités des évaluateurs** (exemple d'orchestration du CDC). | Aucune table : fonctionnalité non couverte. | Équipe BD et IA |
| 9 | `job_criteria.category` : texte libre, ou enum ? | Texte libre ; la route `from-skills` y recopie la famille TECHNICAL ou BEHAVIORAL. | Équipe BD |
| 10 | Valeurs des enums (voir A.4). | Proposées par le backend. | Équipe BD |
| 11 | Le schéma de test ajoute des éléments absents de l'ERD (voir A.5). | Utilisés en test seulement ; le backend n'en dépend pas. | — |
| 12 | **ERD du 21/12/2026 : plus de clé entre `users` et `candidates`** (`candidates.user_id` supprimé, `employees.user_id` remplacé par `employees.candidate_id`). | **Décision de l'équipe backend (21/12/2026)** : un compte CANDIDATE ou EMPLOYEE est rattaché aux fiches candidat **de même email** (sans tenir compte de la casse). L'email d'une fiche qui a un compte ne peut plus être modifié (409 `CANDIDATE_HAS_ACCOUNT`). Un compte du personnel n'est jamais rattaché à une fiche. **Conseil** : un index sur `lower(candidates.email)` accélère ces recherches. | Équipe BD (si un lien par clé est préféré, il faudra rajouter la colonne) |
| 13 | ERD du 21/12/2026 : `documents.storage_provider`, `storage_bucket`, `mime_type`, `file_size` ajoutées. | Intégrées : `local`, NULL, type MIME déduit de l'extension côté serveur, taille en octets. `mime_type` et `file_size` sont exposés par l'API ; `storage_provider`, `storage_bucket` et `storage_key` restent internes. | — |

### B.3 Nullabilité supposée par le backend (à confirmer)

Le backend suppose que ces colonnes **peuvent être NULL**. Toutes les autres sont `NOT NULL`.

| Table | Colonnes nullables | Remarque |
|---|---|---|
| `users` | aucune | — |
| `structures` | `description`, `parent_structure_id` | Structure racine sans parent. |
| `recruitment_requests` | `reason`, `responsibilities`, `contract_type`, `desired_start_date`, `urgency`, `hr_comment`, `decided_by`, `decision_date`, `need_summary`, `missions`, `experience_level`, `required_education`, `team_context`, `constraints` | Un brouillon peut être incomplet ; la complétude est vérifiée à la soumission. |
| `job_skills` | `required_level`, `learning_time`, `justification` | — |
| `job_postings` | `approved_by`, `description`, `responsibilities`, `location`, `contract_type`, `required_documents`, `distribution_channels`, `closing_date`, `ahp_matrix`, `weights_validated_by`, `weights_validated_at` | — |
| `job_criteria` | `requirement_id`, `category`, `synonyms`, `weight`, `minimum_level`, `min_score` | `weight` reste NULL tant que l'AHP n'est pas calculé ; `requirement_id` est NULL pour un critère ajouté à la main. |
| `candidates` | `phone_number` | — |
| `documents` | `application_id`, `storage_bucket`, `mime_type`, `file_size` | Un document peut exister avant la candidature. `storage_bucket` reste NULL en stockage local ; `mime_type` et `file_size` sont toujours remplis par le backend. `storage_provider` est NOT NULL (valeur `local`). |
| `applications` | `cv_id` | — |
| `application_match_assessments` | `criteria_snapshot`, `explanation` | — |
| `interviews` | `location`, `notes` | — |
| `evaluations` | `overall_score`, `recommendation`, `comments`, `submitted_at` | Ces colonnes restent NULL tant que l'évaluation est un brouillon. |
| `criterion_scores` | `comment` | — |
| `decisions` | `reason`, `manager_approved_by`, `manager_approved_at` | Les deux dernières restent NULL tant que le manager n'a pas approuvé. |
| `employees` | `application_id`, `department`, `job_title`, `hire_date` | — |
| `audit_logs` | `user_id`, `entity_id`, `details` | — |

### B.4 Concurrence

Le backend n'utilise pas `SELECT … FOR UPDATE`. En pratique :

- **les doublons** (candidature, évaluation, score) sont rattrapés par la base **seulement si** les contraintes UNIQUE de l'ERD §5 existent. **Elles sont donc importantes** ;
- **la limite de postes** (pas plus d'embauches que `number_of_positions`) est vérifiée uniquement dans le code. Deux approbations simultanées pourraient la dépasser. Le risque est faible pour un MVP ; il est signalé.

---

## C. Questions au coéquipier BD

Pour chaque question : **ce que le backend attend**, puis **ce qui casse** si la réponse est différente.

| # | Question | Ce que le backend attend | Si c'est différent |
|---|---|---|---|
| Q1 | Quand le DDL officiel sera-t-il disponible ? Sous quelle forme (script SQL, migrations…) ? | Un script SQL ou un dump `--schema-only`. | Aucune intégration n'est possible avant. |
| Q2 | Les noms des 17 tables et de leurs colonnes sont-ils **exactement** ceux de l'ERD ? | Oui (voir A.2). | Erreur 500 : il faudra adapter `models.py`. |
| Q3 | Les clés primaires sont-elles des `uuid` ? Sont-elles générées par la base ? | `uuid`, générées en Python (un `DEFAULT` en base ne gêne pas). | Incompatible si `serial` ou `bigint`. |
| Q4 | Les dates sont-elles en `timestamptz` ? | Oui. | Décalages horaires. |
| Q5 | Quelles valeurs d'enum retenez-vous ? Sous quelle forme : `VARCHAR` + CHECK, type `ENUM` PostgreSQL, ou table de référence ? | Les valeurs de A.4, en MAJUSCULES. `VARCHAR` + CHECK de préférence. | 409 à l'écriture, 500 à la lecture. Il faudra aligner `enums.py`. |
| Q6 | Quelles longueurs `VARCHAR` ? | Au moins celles de A.3. | 500 à l'insertion. |
| Q7 | Quelle nullabilité pour les colonnes de B.3 ? | Celle de B.3. | 409 à la création, ou 500 à la lecture. |
| Q8 | `missions`, `required_documents`, `distribution_channels`, `synonyms`, `ahp_matrix`, `criteria_snapshot`, `explanation`, `details` sont-elles en `jsonb` ? | Oui, avec les formes de A.6. | 500 à la lecture. |
| Q9 | Quels types numériques pour `job_criteria.weight`, `application_match_assessments.score` et `evaluations.overall_score` ? | `numeric` sans précision réduite (ou au moins 6 décimales pour `weight`). | Poids et scores faux. |
| Q10 | Les contraintes UNIQUE composites de l'ERD §5 sont-elles présentes ? | Oui (voir A.5). | Doublons possibles en cas de concurrence. |
| Q11 | Comment la FK circulaire `documents` ↔ `applications` est-elle créée ? | Avec `ALTER TABLE` après la création des deux tables. | — |
| Q12 | Y a-t-il des `ON DELETE CASCADE`, des triggers ou des RLS ? | Aucun n'est nécessaire. DELETE autorisé sur `job_skills`, `job_criteria` et `interview_evaluators`. | Les suppressions échouent, ou des données disparaissent sans que le backend le sache. |
| Q13 | `job_criteria.category` : texte libre ou enum ? | Texte libre. | À aligner. |
| Q14 | Faut-il des tables supplémentaires (créneaux, stratégie de diffusion, compétences des évaluateurs) ? | Non pour le MVP actuel (voir B.2). | Nouvelles routes à développer. |
| Q15 | Quelles bases (dev, test, prod), et quels identifiants pour le backend ? Un rôle sans droits DDL ? | Une base `doxa_dev` et une base `doxa_test` distinctes, transmises par variables d'environnement (jamais dans le code). | — |
| Q16 | Le seed des comptes de démo : est-ce vous, ou `scripts/seed_dev.py` ? | Ce script écrit **uniquement** dans `users`, et seulement si le nom de la base contient « dev » ou « test ». | — |

---

## D. Procédure d'intégration

Aucune de ces étapes ne modifie la base officielle. Le backend ne fait **que** des SELECT, INSERT et UPDATE (et des DELETE sur les 3 tables citées).

1. **Recevoir le DDL officiel**, fichier ou dump `pg_dump --schema-only`, du coéquipier BD.
2. **Comparer** avec ce guide : un `diff` entre les colonnes réelles et les tableaux de A.2. Sur une base où le DDL est déjà chargé, cette requête en lecture seule donne la liste des colonnes :
   ```sql
   SELECT table_name, column_name, data_type, character_maximum_length, is_nullable
   FROM information_schema.columns
   WHERE table_schema = 'public'
   ORDER BY table_name, ordinal_position;
   ```
3. **Traiter chaque écart** :
   - nom, type ou nullabilité : adapter `app/db/models.py` (le code s'aligne sur le DDL officiel, pas l'inverse) ;
   - valeurs d'enum : adapter `app/core/enums.py`, puis les fixtures Bruno et les tests qui les citent ;
   - le noter dans `PLAN-ANALYSE.md`, section « Décisions prises ».
4. **Remplacer le schéma de test** : copier le DDL officiel à la place de `tests/schema_from_erd.sql`. Les tests le chargent dans `doxa_test` (le garde-fou de `conftest.py` exige un nom de base terminé par `_test`).
5. **Relancer les tests** : `pytest -q`. Tout échec révèle une incompatibilité ; le message d'erreur PostgreSQL indique la colonne ou la contrainte en cause.
6. **Pointer l'API sur une base de dev** fournie par le coéquipier (`DATABASE_URL` dans `.env`). Ne **jamais** utiliser la base de production pour les tests.
7. **Créer les comptes de démo** : `python scripts/seed_dev.py` (avec l'accord du coéquipier).
8. **Rejouer la collection Bruno** : `./scripts/run_bruno.sh`. Elle couvre les 91 endpoints et le parcours complet.
9. **Vérifier `GET /health`** : il doit répondre `"database": "ok"`.
10. **Annoncer au frontend et à l'IA** que l'API tourne sur la base de dev, et lister les éventuels changements d'enum.
