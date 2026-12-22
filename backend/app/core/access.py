"""Autorisation au niveau des ressources (qui peut voir quel dossier).

La même fonction de périmètre sert pour les listes ET pour les lectures individuelles :
une ressource hors périmètre renvoie 404, ce qui ne révèle pas son existence.

Origine des règles :
- CDC p.4 : chaque acteur accède aux informations nécessaires à son rôle.
- Annexe, entretien 4 : un évaluateur ne doit plus voir les campagnes terminées.

Lien compte ↔ candidat : l'ERD n'a pas de clé entre `users` et `candidates`. Un compte
CANDIDATE ou EMPLOYEE est rattaché aux fiches candidat qui ont le MÊME EMAIL (insensible
à la casse). Décision équipe du 2026-12-21. Conséquence : l'email d'une fiche candidat
qui a un compte ne doit pas changer (contrôlé dans candidates/service.py).
"""

import uuid
from typing import TypeVar

from sqlalchemy import exists, false, func, true
from sqlmodel import Session, SQLModel, select

from app.core.enums import (
    EVALUATION_STAGE_STATUSES,
    JobPostingStatus,
    RequestStatus,
    Role,
)
from app.core.errors import NotFound
from app.db.models import (
    Application,
    Candidate,
    Interview,
    InterviewEvaluator,
    JobPosting,
    RecruitmentRequest,
    User,
)

M = TypeVar("M", bound=SQLModel)

CLOSED_POSTING_STATUSES = (JobPostingStatus.CLOSED, JobPostingStatus.CANCELLED)
# Un candidat embauché passe EMPLOYEE : il garde l'accès à SES dossiers de candidature.
OWN_FILE_ROLES = (Role.CANDIDATE, Role.EMPLOYEE)


def get_or_404(session: Session, model: type[M], obj_id: uuid.UUID, label: str) -> M:
    obj = session.get(model, obj_id)
    if obj is None:
        raise NotFound(f"{label} introuvable")
    return obj


# ---------------------------------------------------------------- demandes
def request_scope(stmt, user: User):
    """`stmt` doit sélectionner depuis RecruitmentRequest."""
    if user.role == Role.MANAGER:
        return stmt.where(RecruitmentRequest.manager_id == user.id)
    if user.role == Role.HR:
        return stmt.where(RecruitmentRequest.status != RequestStatus.DRAFT)
    if user.role == Role.RECRUITER:
        return stmt.where(RecruitmentRequest.status == RequestStatus.APPROVED)
    return stmt.where(false())


def get_visible_request(session: Session, user: User, request_id: uuid.UUID) -> RecruitmentRequest:
    stmt = request_scope(select(RecruitmentRequest).where(RecruitmentRequest.id == request_id), user)
    req = session.exec(stmt).first()
    if req is None:
        raise NotFound("Demande de recrutement introuvable")
    return req


# ------------------------------------------------------------- évaluateurs
def _assigned_to_application(user_id: uuid.UUID):
    return exists(
        select(InterviewEvaluator.interview_id)
        .join(Interview, Interview.id == InterviewEvaluator.interview_id)
        .where(Interview.application_id == Application.id, InterviewEvaluator.evaluator_id == user_id)
    )


def is_assigned_evaluator(session: Session, user_id: uuid.UUID, application_id: uuid.UUID) -> bool:
    stmt = (
        select(InterviewEvaluator.interview_id)
        .join(Interview, Interview.id == InterviewEvaluator.interview_id)
        .where(Interview.application_id == application_id, InterviewEvaluator.evaluator_id == user_id)
    )
    return session.exec(stmt).first() is not None


# ----------------------------------------------------------------- offres
def posting_scope(stmt, user: User):
    """`stmt` doit sélectionner depuis JobPosting."""
    if user.role in (Role.HR, Role.RECRUITER, Role.INTERNAL_EVALUATOR):
        return stmt
    if user.role == Role.MANAGER:
        return stmt.where(
            exists(
                select(RecruitmentRequest.id).where(
                    RecruitmentRequest.id == JobPosting.recruitment_request_id,
                    RecruitmentRequest.manager_id == user.id,
                )
            )
        )
    if user.role == Role.OPERATIONAL_EVALUATOR:
        return stmt.where(
            JobPosting.status.not_in(CLOSED_POSTING_STATUSES),
            exists(
                select(Application.id).where(
                    Application.job_posting_id == JobPosting.id, _assigned_to_application(user.id)
                )
            ),
        )
    if user.role in OWN_FILE_ROLES:
        return stmt.where(
            exists(
                select(Application.id)
                .join(Candidate, Candidate.id == Application.candidate_id)
                .where(Application.job_posting_id == JobPosting.id, owns_candidate(user))
            )
        )
    return stmt.where(false())


def get_visible_posting(session: Session, user: User, posting_id: uuid.UUID) -> JobPosting:
    stmt = posting_scope(select(JobPosting).where(JobPosting.id == posting_id), user)
    posting = session.exec(stmt).first()
    if posting is None:
        raise NotFound("Offre d'emploi introuvable")
    return posting


# ------------------------------------------------------------ candidatures
def application_scope(stmt, user: User):
    """`stmt` doit sélectionner depuis Application."""
    if user.role in (Role.HR, Role.RECRUITER):
        return stmt.where(true())
    if user.role == Role.MANAGER:
        return stmt.where(
            exists(
                select(JobPosting.id)
                .join(RecruitmentRequest, RecruitmentRequest.id == JobPosting.recruitment_request_id)
                .where(JobPosting.id == Application.job_posting_id, RecruitmentRequest.manager_id == user.id)
            )
        )
    if user.role == Role.INTERNAL_EVALUATOR:
        return stmt.where(Application.status.in_(EVALUATION_STAGE_STATUSES))
    if user.role == Role.OPERATIONAL_EVALUATOR:
        return stmt.where(
            _assigned_to_application(user.id),
            exists(
                select(JobPosting.id).where(
                    JobPosting.id == Application.job_posting_id,
                    JobPosting.status.not_in(CLOSED_POSTING_STATUSES),
                )
            ),
        )
    if user.role in OWN_FILE_ROLES:
        return stmt.where(
            exists(
                select(Candidate.id).where(Candidate.id == Application.candidate_id, owns_candidate(user))
            )
        )
    return stmt.where(false())


def get_visible_application(session: Session, user: User, application_id: uuid.UUID) -> Application:
    stmt = application_scope(select(Application).where(Application.id == application_id), user)
    app = session.exec(stmt).first()
    if app is None:
        raise NotFound("Candidature introuvable")
    return app


def application_context(session: Session, app: Application) -> tuple[JobPosting, RecruitmentRequest]:
    posting = session.get(JobPosting, app.job_posting_id)
    req = session.get(RecruitmentRequest, posting.recruitment_request_id)
    return posting, req


def owns_candidate(user: User):
    """Condition SQL : la fiche `Candidate` appartient au compte `user` (même email)."""
    return func.lower(Candidate.email) == user.email.lower()


def candidate_of_user(session: Session, user: User) -> Candidate | None:
    """Fiche candidat du compte. Si plusieurs fiches partagent l'email, la plus ancienne."""
    if user.role not in OWN_FILE_ROLES:
        return None
    stmt = select(Candidate).where(owns_candidate(user)).order_by(Candidate.created_at, Candidate.id)
    return session.exec(stmt).first()


def account_of_candidate(session: Session, candidate: Candidate) -> User | None:
    """Compte rattaché à une fiche candidat (même email), quel que soit son rôle."""
    return session.exec(select(User).where(func.lower(User.email) == candidate.email.lower())).first()
