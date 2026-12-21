"""Valeurs autorisées des colonnes varchar.

Source :
- [ERD] = fixé par l'ERD (section 5 « Constraints »).
- [À CONFIRMER] = proposé par le backend, validé par l'équipe le 2026-12-21,
  À CONFIRMER avec le coéquipier BD (contraintes CHECK de la vraie base).
Toute modification doit se faire ICI uniquement.
"""

from enum import StrEnum


class Role(StrEnum):  # [ERD]
    MANAGER = "MANAGER"
    HR = "HR"
    RECRUITER = "RECRUITER"
    INTERNAL_EVALUATOR = "INTERNAL_EVALUATOR"
    OPERATIONAL_EVALUATOR = "OPERATIONAL_EVALUATOR"
    CANDIDATE = "CANDIDATE"
    EMPLOYEE = "EMPLOYEE"


STAFF_ROLES = (
    Role.MANAGER,
    Role.HR,
    Role.RECRUITER,
    Role.INTERNAL_EVALUATOR,
    Role.OPERATIONAL_EVALUATOR,
)


class SkillFamily(StrEnum):  # [ERD]
    TECHNICAL = "TECHNICAL"
    BEHAVIORAL = "BEHAVIORAL"


class SkillCategory(StrEnum):  # [ERD]
    MUST_HAVE = "MUST_HAVE"
    NICE_TO_HAVE = "NICE_TO_HAVE"


class RequestReason(StrEnum):  # [À CONFIRMER] dérivé du CDC, étape 1
    DEPARTURE = "DEPARTURE"
    NEW_POSITION = "NEW_POSITION"
    ACTIVITY_INCREASE = "ACTIVITY_INCREASE"
    OTHER = "OTHER"


class Urgency(StrEnum):  # [À CONFIRMER]
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ContractType(StrEnum):  # [À CONFIRMER]
    CDI = "CDI"
    CDD = "CDD"
    INTERNSHIP = "INTERNSHIP"
    FREELANCE = "FREELANCE"


class RequestStatus(StrEnum):  # [À CONFIRMER]
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class JobPostingStatus(StrEnum):  # [À CONFIRMER]
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    PUBLISHED = "PUBLISHED"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"


class DistributionChannel(StrEnum):  # dérivé du CDC, étape 4 (stocké en JSONB)
    INTERNAL = "INTERNAL"
    JOB_BOARD = "JOB_BOARD"
    PROFESSIONAL_NETWORK = "PROFESSIONAL_NETWORK"
    RECRUITMENT_AGENCY = "RECRUITMENT_AGENCY"


class ApplicationStatus(StrEnum):  # [À CONFIRMER]
    RECEIVED = "RECEIVED"
    SHORTLISTED = "SHORTLISTED"
    REJECTED = "REJECTED"
    IN_EVALUATION = "IN_EVALUATION"
    EVALUATED = "EVALUATED"
    HIRED = "HIRED"
    NOT_SELECTED = "NOT_SELECTED"
    WITHDRAWN = "WITHDRAWN"


# Candidatures entrées dans la phase d'évaluation (visibles par l'évaluateur interne).
EVALUATION_STAGE_STATUSES = (
    ApplicationStatus.SHORTLISTED,
    ApplicationStatus.IN_EVALUATION,
    ApplicationStatus.EVALUATED,
    ApplicationStatus.HIRED,
    ApplicationStatus.NOT_SELECTED,
)


class InterviewStatus(StrEnum):  # [À CONFIRMER]
    PROPOSED = "PROPOSED"
    CONFIRMED = "CONFIRMED"
    RESCHEDULE_REQUESTED = "RESCHEDULE_REQUESTED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class Recommendation(StrEnum):  # [À CONFIRMER]
    RECOMMENDED = "RECOMMENDED"
    RECOMMENDED_WITH_RESERVATIONS = "RECOMMENDED_WITH_RESERVATIONS"
    NOT_RECOMMENDED = "NOT_RECOMMENDED"


class DecisionType(StrEnum):  # [À CONFIRMER]
    HIRE = "HIRE"
    REJECT = "REJECT"
    NO_HIRE = "NO_HIRE"  # « ne retenir personne », enregistré sur chaque candidature


class DocumentType(StrEnum):  # [À CONFIRMER]
    CV = "CV"
    COVER_LETTER = "COVER_LETTER"
    DIPLOMA = "DIPLOMA"
    OTHER = "OTHER"


class EmploymentStatus(StrEnum):  # [À CONFIRMER]
    ACTIVE = "ACTIVE"
    ON_PROBATION = "ON_PROBATION"
    TERMINATED = "TERMINATED"
