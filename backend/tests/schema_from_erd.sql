-- =====================================================================
-- SCHÉMA DE TEST UNIQUEMENT — dérivé de l'ERD « Updated ERD (with AHP) ».
-- Utilisé seulement par pytest, dans une base dont le nom finit par _test.
-- Ce n'est PAS le schéma officiel : celui-ci appartient au coéquipier BD.
-- À REMPLACER par son DDL dès qu'il est disponible (voir README).
-- Contraintes reprises de l'ERD §5. Nullabilité : hypothèses à confirmer.
-- Mis à jour le 2026-12-21 : ERD sans candidates.user_id, employees.candidate_id,
-- colonnes de stockage dans documents.
-- =====================================================================

CREATE TABLE users (
    id uuid PRIMARY KEY,
    first_name varchar NOT NULL,
    last_name varchar NOT NULL,
    email varchar NOT NULL UNIQUE CHECK (email = lower(email)),
    password_hash varchar NOT NULL,
    role varchar NOT NULL CHECK (role IN ('MANAGER','HR','RECRUITER','INTERNAL_EVALUATOR',
                                          'OPERATIONAL_EVALUATOR','CANDIDATE','EMPLOYEE')),
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE structures (
    id uuid PRIMARY KEY,
    name varchar NOT NULL,
    description text,
    parent_structure_id uuid REFERENCES structures(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE recruitment_requests (
    id uuid PRIMARY KEY,
    structure_id uuid NOT NULL REFERENCES structures(id),
    manager_id uuid NOT NULL REFERENCES users(id),
    title varchar NOT NULL,
    reason varchar,
    number_of_positions integer NOT NULL CHECK (number_of_positions >= 1),
    responsibilities text,
    contract_type varchar,
    desired_start_date date,
    urgency varchar,
    status varchar NOT NULL,
    hr_comment text,
    decided_by uuid REFERENCES users(id),
    decision_date timestamptz,
    need_summary text,
    missions jsonb,
    experience_level varchar,
    required_education varchar,
    team_context text,
    constraints text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE job_skills (
    id uuid PRIMARY KEY,
    recruitment_request_id uuid NOT NULL REFERENCES recruitment_requests(id) ON DELETE CASCADE,
    name varchar NOT NULL,
    family varchar NOT NULL CHECK (family IN ('TECHNICAL','BEHAVIORAL')),
    category varchar NOT NULL CHECK (category IN ('MUST_HAVE','NICE_TO_HAVE')),
    required_level varchar,
    needed_day_one boolean NOT NULL DEFAULT false,
    learnable_after_hiring boolean NOT NULL DEFAULT false,
    learning_time varchar,
    internal_training boolean NOT NULL DEFAULT false,
    justification text
);

CREATE TABLE job_postings (
    id uuid PRIMARY KEY,
    recruitment_request_id uuid NOT NULL REFERENCES recruitment_requests(id),
    created_by uuid NOT NULL REFERENCES users(id),
    approved_by uuid REFERENCES users(id),
    title varchar NOT NULL,
    description text,
    responsibilities text,
    location varchar,
    contract_type varchar,
    required_documents jsonb,
    distribution_channels jsonb,
    closing_date date,
    status varchar NOT NULL,
    version integer NOT NULL DEFAULT 1,
    ahp_matrix jsonb,
    weights_validated_by uuid REFERENCES users(id),
    weights_validated_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE job_criteria (
    id uuid PRIMARY KEY,
    job_posting_id uuid NOT NULL REFERENCES job_postings(id),
    requirement_id uuid REFERENCES job_skills(id),
    category varchar,
    value text NOT NULL,
    synonyms jsonb,
    is_mandatory boolean NOT NULL DEFAULT false,
    weight numeric CHECK (weight >= 0 AND weight <= 1),
    minimum_level varchar,
    min_score smallint CHECK (min_score BETWEEN 1 AND 5),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE candidates (
    id uuid PRIMARY KEY,
    first_name varchar NOT NULL,
    last_name varchar NOT NULL,
    email varchar NOT NULL,
    phone_number varchar,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE documents (
    id uuid PRIMARY KEY,
    candidate_id uuid NOT NULL REFERENCES candidates(id),
    application_id uuid,  -- FK ajoutée après applications (référence circulaire)
    document_type varchar NOT NULL,
    file_name varchar NOT NULL,
    storage_provider varchar NOT NULL,
    storage_bucket varchar,
    storage_key text NOT NULL,
    mime_type varchar,
    file_size bigint,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE applications (
    id uuid PRIMARY KEY,
    candidate_id uuid NOT NULL REFERENCES candidates(id),
    job_posting_id uuid NOT NULL REFERENCES job_postings(id),
    cv_id uuid REFERENCES documents(id),
    status varchar NOT NULL,
    applied_at timestamptz NOT NULL DEFAULT now(),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_applications_candidate_posting UNIQUE (candidate_id, job_posting_id)
);

ALTER TABLE documents
    ADD CONSTRAINT fk_documents_application FOREIGN KEY (application_id) REFERENCES applications(id);

CREATE TABLE application_match_assessments (
    id uuid PRIMARY KEY,
    application_id uuid NOT NULL REFERENCES applications(id),
    score numeric NOT NULL,
    scoring_version varchar NOT NULL,
    criteria_snapshot jsonb,
    explanation jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE interviews (
    id uuid PRIMARY KEY,
    application_id uuid NOT NULL REFERENCES applications(id),
    scheduled_at timestamptz NOT NULL,
    location varchar,
    status varchar NOT NULL,
    notes text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE interview_evaluators (
    interview_id uuid NOT NULL REFERENCES interviews(id),
    evaluator_id uuid NOT NULL REFERENCES users(id),
    PRIMARY KEY (interview_id, evaluator_id)
);

CREATE TABLE evaluations (
    id uuid PRIMARY KEY,
    interview_id uuid NOT NULL REFERENCES interviews(id),
    evaluator_id uuid NOT NULL REFERENCES users(id),
    overall_score numeric,
    recommendation varchar,
    comments text,
    submitted_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_evaluations_interview_evaluator UNIQUE (interview_id, evaluator_id)
);

CREATE TABLE criterion_scores (
    id uuid PRIMARY KEY,
    application_id uuid NOT NULL REFERENCES applications(id),
    criterion_id uuid NOT NULL REFERENCES job_criteria(id),
    author_id uuid NOT NULL REFERENCES users(id),
    score smallint NOT NULL CHECK (score BETWEEN 1 AND 5),
    comment text,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_criterion_scores UNIQUE (application_id, criterion_id, author_id)
);

CREATE TABLE decisions (
    id uuid PRIMARY KEY,
    application_id uuid NOT NULL REFERENCES applications(id),
    decided_by uuid NOT NULL REFERENCES users(id),
    decision varchar NOT NULL,
    reason text,
    decided_at timestamptz NOT NULL DEFAULT now(),
    manager_approved_by uuid REFERENCES users(id),
    manager_approved_at timestamptz
);

CREATE TABLE audit_logs (
    id uuid PRIMARY KEY,
    user_id uuid REFERENCES users(id),
    action varchar NOT NULL,
    entity_type varchar NOT NULL,
    entity_id uuid,
    details jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- Ajout du 2026-12-22 : notifications in-app (PRD FR-NOT-01, docs/architecture/ERD.md §4.8).
-- Absente de l'ERD du coéquipier BD : DDL à lui transmettre pour la vraie base.
CREATE TABLE notifications (
    id uuid PRIMARY KEY,
    recipient_id uuid NOT NULL REFERENCES users(id),
    event_type varchar(100) NOT NULL,
    title varchar(200) NOT NULL,
    message text NOT NULL,
    related_entity_type varchar(50),
    related_entity_id uuid,
    read_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_notifications_recipient_unread ON notifications (recipient_id, created_at DESC)
    WHERE read_at IS NULL;

CREATE TABLE employees (
    id uuid PRIMARY KEY,
    candidate_id uuid NOT NULL UNIQUE REFERENCES candidates(id),
    application_id uuid UNIQUE REFERENCES applications(id),
    employee_number varchar NOT NULL UNIQUE,
    department varchar,
    job_title varchar,
    hire_date date,
    employment_status varchar NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
