"""Mapping SQLModel des 17 tables de l'ERD « Training Camp XIII — Updated ERD (with AHP) »,
version transmise le 2026-12-21 (sans candidates.user_id ; employees.candidate_id ;
métadonnées de stockage dans documents), plus la table `notifications` (PRD FR-NOT-01),
ajoutée le 2026-12-22 et à transmettre au coéquipier BD.

RÈGLES :
- Ces classes DÉCRIVENT des tables existantes, gérées par le coéquipier BD.
- Ne jamais appeler SQLModel.metadata.create_all() ni lancer de migration depuis le backend.
- Noms de tables et de colonnes = ERD, à l'identique.
- La nullabilité et les longueurs ne figurent pas dans l'ERD : celles choisies ici sont
  À CONFIRMER avec le DDL réel (voir IMPLEMENTATION-REPORT.md, section C).
- Les schémas Pydantic d'entrée/sortie de l'API sont dans app/modules/*/schemas.py,
  jamais ici.
"""

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, Numeric, SmallInteger, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(UTC)


def _ts(nullable: bool = False, onupdate: bool = False) -> Any:
    kwargs: dict[str, Any] = {"sa_type": DateTime(timezone=True), "nullable": nullable}
    if onupdate:
        kwargs["sa_column_kwargs"] = {"onupdate": utcnow}
    return kwargs


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    first_name: str
    last_name: str
    email: str = Field(unique=True)
    password_hash: str
    role: str
    is_active: bool = True
    created_at: datetime = Field(default_factory=utcnow, **_ts())
    updated_at: datetime = Field(default_factory=utcnow, **_ts(onupdate=True))


class Structure(SQLModel, table=True):
    __tablename__ = "structures"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str
    description: str | None = Field(default=None, sa_type=Text)
    parent_structure_id: uuid.UUID | None = Field(default=None, foreign_key="structures.id")
    created_at: datetime = Field(default_factory=utcnow, **_ts())
    updated_at: datetime = Field(default_factory=utcnow, **_ts(onupdate=True))


class RecruitmentRequest(SQLModel, table=True):
    __tablename__ = "recruitment_requests"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    structure_id: uuid.UUID = Field(foreign_key="structures.id")
    manager_id: uuid.UUID = Field(foreign_key="users.id")
    title: str
    reason: str | None = None
    number_of_positions: int
    responsibilities: str | None = Field(default=None, sa_type=Text)
    contract_type: str | None = None
    desired_start_date: date | None = None
    urgency: str | None = None
    status: str
    hr_comment: str | None = Field(default=None, sa_type=Text)
    decided_by: uuid.UUID | None = Field(default=None, foreign_key="users.id")
    decision_date: datetime | None = Field(default=None, **_ts(nullable=True))
    need_summary: str | None = Field(default=None, sa_type=Text)
    missions: Any | None = Field(default=None, sa_type=JSONB)
    experience_level: str | None = None
    required_education: str | None = None
    team_context: str | None = Field(default=None, sa_type=Text)
    constraints: str | None = Field(default=None, sa_type=Text)
    created_at: datetime = Field(default_factory=utcnow, **_ts())
    updated_at: datetime = Field(default_factory=utcnow, **_ts(onupdate=True))


class JobSkill(SQLModel, table=True):
    __tablename__ = "job_skills"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    recruitment_request_id: uuid.UUID = Field(foreign_key="recruitment_requests.id")
    name: str
    family: str
    category: str
    required_level: str | None = None
    needed_day_one: bool = False
    learnable_after_hiring: bool = False
    learning_time: str | None = None
    internal_training: bool = False
    justification: str | None = Field(default=None, sa_type=Text)


class JobPosting(SQLModel, table=True):
    __tablename__ = "job_postings"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    recruitment_request_id: uuid.UUID = Field(foreign_key="recruitment_requests.id")
    created_by: uuid.UUID = Field(foreign_key="users.id")
    approved_by: uuid.UUID | None = Field(default=None, foreign_key="users.id")
    title: str
    description: str | None = Field(default=None, sa_type=Text)
    responsibilities: str | None = Field(default=None, sa_type=Text)
    location: str | None = None
    contract_type: str | None = None
    required_documents: Any | None = Field(default=None, sa_type=JSONB)
    distribution_channels: Any | None = Field(default=None, sa_type=JSONB)
    closing_date: date | None = None
    status: str
    version: int = 1
    ahp_matrix: Any | None = Field(default=None, sa_type=JSONB)
    weights_validated_by: uuid.UUID | None = Field(default=None, foreign_key="users.id")
    weights_validated_at: datetime | None = Field(default=None, **_ts(nullable=True))
    created_at: datetime = Field(default_factory=utcnow, **_ts())
    updated_at: datetime = Field(default_factory=utcnow, **_ts(onupdate=True))


class JobCriterion(SQLModel, table=True):
    __tablename__ = "job_criteria"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    job_posting_id: uuid.UUID = Field(foreign_key="job_postings.id")
    requirement_id: uuid.UUID | None = Field(default=None, foreign_key="job_skills.id")
    category: str | None = None
    value: str = Field(sa_type=Text)
    synonyms: Any | None = Field(default=None, sa_type=JSONB)
    is_mandatory: bool = False
    weight: float | None = Field(default=None, sa_type=Numeric(asdecimal=False))
    minimum_level: str | None = None
    min_score: int | None = Field(default=None, sa_type=SmallInteger)
    created_at: datetime = Field(default_factory=utcnow, **_ts())
    updated_at: datetime = Field(default_factory=utcnow, **_ts(onupdate=True))


class Candidate(SQLModel, table=True):
    __tablename__ = "candidates"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    # Pas de lien direct vers users dans l'ERD : un compte CANDIDATE/EMPLOYEE est rattaché
    # aux fiches candidat de même email (décision du 2026-12-21, voir app/core/access.py).
    first_name: str
    last_name: str
    email: str
    phone_number: str | None = None
    created_at: datetime = Field(default_factory=utcnow, **_ts())
    updated_at: datetime = Field(default_factory=utcnow, **_ts(onupdate=True))


class Application(SQLModel, table=True):
    __tablename__ = "applications"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    candidate_id: uuid.UUID = Field(foreign_key="candidates.id")
    job_posting_id: uuid.UUID = Field(foreign_key="job_postings.id")
    cv_id: uuid.UUID | None = Field(default=None, foreign_key="documents.id")
    status: str
    applied_at: datetime = Field(default_factory=utcnow, **_ts())
    created_at: datetime = Field(default_factory=utcnow, **_ts())
    updated_at: datetime = Field(default_factory=utcnow, **_ts(onupdate=True))


class Document(SQLModel, table=True):
    __tablename__ = "documents"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    candidate_id: uuid.UUID = Field(foreign_key="candidates.id")
    application_id: uuid.UUID | None = Field(default=None, foreign_key="applications.id")
    document_type: str
    file_name: str
    storage_provider: str = "local"  # stockage actuel : disque local (STORAGE_DIR)
    storage_bucket: str | None = None  # inutilisé en stockage local
    storage_key: str = Field(sa_type=Text)
    mime_type: str | None = None
    file_size: int | None = Field(default=None, sa_type=BigInteger)  # en octets
    created_at: datetime = Field(default_factory=utcnow, **_ts())


class ApplicationMatchAssessment(SQLModel, table=True):
    __tablename__ = "application_match_assessments"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    application_id: uuid.UUID = Field(foreign_key="applications.id")
    score: float = Field(sa_type=Numeric(asdecimal=False))
    scoring_version: str
    criteria_snapshot: Any | None = Field(default=None, sa_type=JSONB)
    explanation: Any | None = Field(default=None, sa_type=JSONB)
    created_at: datetime = Field(default_factory=utcnow, **_ts())


class Interview(SQLModel, table=True):
    __tablename__ = "interviews"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    application_id: uuid.UUID = Field(foreign_key="applications.id")
    scheduled_at: datetime = Field(**_ts())
    location: str | None = None
    status: str
    notes: str | None = Field(default=None, sa_type=Text)
    created_at: datetime = Field(default_factory=utcnow, **_ts())
    updated_at: datetime = Field(default_factory=utcnow, **_ts(onupdate=True))


class InterviewEvaluator(SQLModel, table=True):
    __tablename__ = "interview_evaluators"

    interview_id: uuid.UUID = Field(foreign_key="interviews.id", primary_key=True)
    evaluator_id: uuid.UUID = Field(foreign_key="users.id", primary_key=True)


class Evaluation(SQLModel, table=True):
    __tablename__ = "evaluations"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    interview_id: uuid.UUID = Field(foreign_key="interviews.id")
    evaluator_id: uuid.UUID = Field(foreign_key="users.id")
    overall_score: float | None = Field(default=None, sa_type=Numeric(asdecimal=False))
    recommendation: str | None = None
    comments: str | None = Field(default=None, sa_type=Text)
    submitted_at: datetime | None = Field(default=None, **_ts(nullable=True))
    created_at: datetime = Field(default_factory=utcnow, **_ts())
    updated_at: datetime = Field(default_factory=utcnow, **_ts(onupdate=True))


class CriterionScore(SQLModel, table=True):
    __tablename__ = "criterion_scores"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    application_id: uuid.UUID = Field(foreign_key="applications.id")
    criterion_id: uuid.UUID = Field(foreign_key="job_criteria.id")
    author_id: uuid.UUID = Field(foreign_key="users.id")
    score: int = Field(sa_type=SmallInteger)
    comment: str | None = Field(default=None, sa_type=Text)
    created_at: datetime = Field(default_factory=utcnow, **_ts())


class Decision(SQLModel, table=True):
    __tablename__ = "decisions"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    application_id: uuid.UUID = Field(foreign_key="applications.id")
    decided_by: uuid.UUID = Field(foreign_key="users.id")
    decision: str
    reason: str | None = Field(default=None, sa_type=Text)
    decided_at: datetime = Field(default_factory=utcnow, **_ts())
    manager_approved_by: uuid.UUID | None = Field(default=None, foreign_key="users.id")
    manager_approved_at: datetime | None = Field(default=None, **_ts(nullable=True))


class AuditLog(SQLModel, table=True):
    __tablename__ = "audit_logs"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID | None = Field(default=None, foreign_key="users.id")
    action: str
    entity_type: str
    entity_id: uuid.UUID | None = None
    details: Any | None = Field(default=None, sa_type=JSONB)
    created_at: datetime = Field(default_factory=utcnow, **_ts())


class Notification(SQLModel, table=True):
    """Notification in-app (PRD FR-NOT-01, ERD docs §4.8). Ajoutée le 2026-12-22 :
    table absente de l'ERD du coéquipier BD, à lui transmettre (voir tests/schema_from_erd.sql)."""

    __tablename__ = "notifications"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    recipient_id: uuid.UUID = Field(foreign_key="users.id")
    event_type: str = Field(max_length=100)
    title: str = Field(max_length=200)
    message: str = Field(sa_type=Text)
    # Simple référence (pas de FK) : la notification peut pointer vers n'importe quelle entité.
    related_entity_type: str | None = Field(default=None, max_length=50)
    related_entity_id: uuid.UUID | None = None
    read_at: datetime | None = Field(default=None, **_ts(nullable=True))
    created_at: datetime = Field(default_factory=utcnow, **_ts())


class Employee(SQLModel, table=True):
    __tablename__ = "employees"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    candidate_id: uuid.UUID = Field(foreign_key="candidates.id", unique=True)
    application_id: uuid.UUID | None = Field(default=None, foreign_key="applications.id", unique=True)
    employee_number: str = Field(unique=True)
    department: str | None = None
    job_title: str | None = None
    hire_date: date | None = None
    employment_status: str
    created_at: datetime = Field(default_factory=utcnow, **_ts())
    updated_at: datetime = Field(default_factory=utcnow, **_ts(onupdate=True))
