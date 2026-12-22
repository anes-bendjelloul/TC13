"""Étapes 5, 6 et 8 du CDC.

    RECEIVED -> SHORTLISTED | REJECTED        (recruteur, motif obligatoire)
    SHORTLISTED -> IN_EVALUATION              (automatique au premier entretien planifié)
    IN_EVALUATION -> EVALUATED                (recruteur transmet à la DRH ; au moins une évaluation soumise)
    EVALUATED -> IN_EVALUATION                (DRH ou manager demande un complément)
    EVALUATED -> HIRED | NOT_SELECTED         (décision finalisée, module decisions)
    non final -> WITHDRAWN                    (le candidat se retire ; saisi par le recruteur)
"""

import uuid
from datetime import UTC, datetime

from sqlmodel import Session, select

from app.core.access import application_context, application_scope, get_or_404, get_visible_application
from app.core.enums import ApplicationStatus, DocumentType, JobPostingStatus, Role
from app.core.errors import BusinessRuleViolation, Conflict, Forbidden, InvalidTransition, NotFound
from app.core.pagination import PageParams, paginate
from app.db.models import (
    Application,
    ApplicationMatchAssessment,
    Candidate,
    Decision,
    Document,
    Evaluation,
    Interview,
    JobPosting,
    User,
)
from app.modules.applications.schemas import (
    ApplicationCreate,
    ApplicationDetail,
    ApplicationListItem,
    ApplicationRead,
    CandidateBrief,
    ScreeningDecision,
)
from app.modules.audit.service import record
from app.modules.notifications.service import notify
from app.modules.users.service import active_user_ids_by_role

FINAL_STATUSES = (ApplicationStatus.HIRED, ApplicationStatus.NOT_SELECTED, ApplicationStatus.REJECTED,
                  ApplicationStatus.WITHDRAWN)


def check_cv(session: Session, cv_id: uuid.UUID, candidate_id: uuid.UUID) -> None:
    """ERD : applications.cv_id doit être un CV du même candidat."""
    doc = session.get(Document, cv_id)
    if doc is None:
        raise NotFound("Document introuvable")
    if doc.candidate_id != candidate_id:
        raise BusinessRuleViolation("Le CV doit appartenir au candidat de la candidature", code="CV_NOT_OWNED")
    if doc.document_type != DocumentType.CV:
        raise BusinessRuleViolation("Le document sélectionné n'est pas un CV", code="NOT_A_CV")


def set_status(session: Session, actor: User, app: Application, new_status: ApplicationStatus,
               details: dict | None = None) -> None:
    old = app.status
    app.status = new_status
    session.add(app)
    record(session, actor, f"application.{new_status.lower()}", "application", app.id,
           {"from": old, "to": new_status, **(details or {})})


def create_application(session: Session, recruiter: User, data: ApplicationCreate) -> Application:
    candidate = get_or_404(session, Candidate, data.candidate_id, "Candidat")
    posting = get_or_404(session, JobPosting, data.job_posting_id, "Offre d'emploi")
    if posting.status != JobPostingStatus.PUBLISHED:
        raise InvalidTransition("Les candidatures ne sont enregistrées que sur une offre publiée")
    duplicate = session.exec(
        select(Application.id).where(Application.candidate_id == candidate.id,
                                     Application.job_posting_id == posting.id)
    ).first()
    if duplicate:
        raise Conflict("Ce candidat a déjà une candidature sur cette offre", code="DUPLICATE_APPLICATION")
    if data.cv_id:
        check_cv(session, data.cv_id, candidate.id)
    app = Application(
        candidate_id=candidate.id,
        job_posting_id=posting.id,
        cv_id=data.cv_id,
        status=ApplicationStatus.RECEIVED,
        applied_at=data.applied_at or datetime.now(UTC),
    )
    session.add(app)
    record(session, recruiter, "application.created", "application", app.id,
           {"candidate_id": candidate.id, "job_posting_id": posting.id})
    session.commit()
    session.refresh(app)
    return app


def _with_candidates(session: Session, apps: list[Application]) -> list[ApplicationListItem]:
    ids = {a.candidate_id for a in apps}
    candidates = {c.id: c for c in session.exec(select(Candidate).where(Candidate.id.in_(ids)))} if ids else {}
    return [
        ApplicationListItem(
            **ApplicationRead.model_validate(a).model_dump(),
            candidate=CandidateBrief.model_validate(candidates[a.candidate_id]),
        )
        for a in apps
    ]


def list_applications(session: Session, user: User, params: PageParams, job_posting_id: uuid.UUID | None,
                      status_filter: ApplicationStatus | None, candidate_id: uuid.UUID | None):
    stmt = application_scope(select(Application), user)
    if job_posting_id:
        stmt = stmt.where(Application.job_posting_id == job_posting_id)
    if status_filter:
        stmt = stmt.where(Application.status == status_filter)
    if candidate_id:
        stmt = stmt.where(Application.candidate_id == candidate_id)
    items, total = paginate(session, stmt, params, order_by=[Application.applied_at.desc(), Application.id])
    return _with_candidates(session, items), total


def to_detail(session: Session, app: Application) -> ApplicationDetail:
    posting = session.get(JobPosting, app.job_posting_id)
    latest = session.exec(
        select(ApplicationMatchAssessment)
        .where(ApplicationMatchAssessment.application_id == app.id)
        .order_by(ApplicationMatchAssessment.created_at.desc())
    ).first()
    item = _with_candidates(session, [app])[0]
    return ApplicationDetail(
        **item.model_dump(),
        job_posting_title=posting.title,
        latest_match_score=latest.score if latest else None,
        latest_match_at=latest.created_at if latest else None,
    )


def update_cv(session: Session, recruiter: User, application_id: uuid.UUID, cv_id: uuid.UUID) -> Application:
    app = get_visible_application(session, recruiter, application_id)
    if app.status in FINAL_STATUSES:
        raise InvalidTransition(f"Candidature clôturée ({app.status})")
    check_cv(session, cv_id, app.candidate_id)
    app.cv_id = cv_id
    session.add(app)
    record(session, recruiter, "application.cv_selected", "application", app.id, {"cv_id": cv_id})
    session.commit()
    session.refresh(app)
    return app


def screen(session: Session, recruiter: User, application_id: uuid.UUID, data: ScreeningDecision) -> Application:
    app = get_visible_application(session, recruiter, application_id)
    if app.status != ApplicationStatus.RECEIVED:
        raise InvalidTransition(f"Seule une candidature reçue peut être présélectionnée (statut : {app.status})")
    new = ApplicationStatus.SHORTLISTED if data.decision == "SHORTLIST" else ApplicationStatus.REJECTED
    # Le score IA n'intervient pas ici : la décision appartient au recruteur.
    set_status(session, recruiter, app, new, {"reason": data.reason})
    session.commit()
    session.refresh(app)
    return app


def forward_to_hr(session: Session, recruiter: User, application_id: uuid.UUID, summary: str | None) -> Application:
    app = get_visible_application(session, recruiter, application_id)
    if app.status != ApplicationStatus.IN_EVALUATION:
        raise InvalidTransition(f"La candidature doit être en évaluation (statut : {app.status})")
    submitted = session.exec(
        select(Evaluation.id)
        .join(Interview, Interview.id == Evaluation.interview_id)
        .where(Interview.application_id == app.id, Evaluation.submitted_at.is_not(None))
    ).first()
    if submitted is None:
        raise BusinessRuleViolation("Au moins une évaluation soumise est nécessaire avant la transmission à la DRH",
                                    code="NO_SUBMITTED_EVALUATION")
    set_status(session, recruiter, app, ApplicationStatus.EVALUATED, {"summary": summary})
    notify(session, active_user_ids_by_role(session, Role.HR), "application.forwarded_to_hr",
           "Candidature transmise", "Une candidature évaluée attend votre décision.", "application", app.id,
           actor=recruiter)
    session.commit()
    session.refresh(app)
    return app


def has_final_decision(session: Session, application_id: uuid.UUID) -> bool:
    return session.exec(
        select(Decision.id).where(Decision.application_id == application_id,
                                  Decision.manager_approved_at.is_not(None))
    ).first() is not None


def request_complement(session: Session, user: User, application_id: uuid.UUID, reason: str) -> Application:
    """CDC étape 9 : « Dossier suffisant ? Non, demander un complément »."""
    app = get_visible_application(session, user, application_id)
    if user.role == Role.MANAGER:
        _, req = application_context(session, app)
        if req.manager_id != user.id:
            raise Forbidden("Seul le manager demandeur peut demander un complément")
    if app.status != ApplicationStatus.EVALUATED:
        raise InvalidTransition("Un complément ne peut être demandé que sur une candidature transmise à la DRH")
    if has_final_decision(session, app.id):
        raise InvalidTransition("Une décision finale a déjà été enregistrée")
    set_status(session, user, app, ApplicationStatus.IN_EVALUATION, {"reason": reason, "complement": True})
    session.commit()
    session.refresh(app)
    return app


def withdraw(session: Session, recruiter: User, application_id: uuid.UUID, reason: str) -> Application:
    app = get_visible_application(session, recruiter, application_id)
    if app.status in FINAL_STATUSES:
        raise InvalidTransition(f"Candidature déjà clôturée ({app.status})")
    set_status(session, recruiter, app, ApplicationStatus.WITHDRAWN, {"reason": reason})
    session.commit()
    session.refresh(app)
    return app
