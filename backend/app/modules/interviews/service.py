"""Étape 7 du CDC : l'évaluateur interne organise les entretiens et désigne les évaluateurs.

    PROPOSED -> CONFIRMED              (candidat, ou évaluateur interne pour une confirmation par téléphone)
    PROPOSED|CONFIRMED -> RESCHEDULE_REQUESTED (candidat : demande d'une autre date)
    * -> PROPOSED                      (évaluateur interne : nouvelle date)
    CONFIRMED -> COMPLETED             (évaluateur interne ou évaluateur affecté)
    non terminé -> CANCELLED           (évaluateur interne)
Les tables de créneaux et de disponibilités sont reportées (ERD §7).
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import exists
from sqlmodel import Session, select

from app.core.access import (
    CLOSED_POSTING_STATUSES,
    account_of_candidate,
    application_context,
    application_scope,
    get_visible_application,
)
from app.core.enums import ApplicationStatus, InterviewStatus, Role
from app.core.errors import BusinessRuleViolation, Conflict, Forbidden, InvalidTransition, NotFound
from app.core.pagination import PageParams, paginate
from app.db.models import Application, Candidate, Evaluation, Interview, InterviewEvaluator, User
from app.modules.applications.service import set_status
from app.modules.audit.service import record
from app.modules.interviews.schemas import InterviewCreate, InterviewDetail, InterviewRead, InterviewUpdate
from app.modules.notifications.service import notify
from app.modules.users.schemas import UserBrief
from app.modules.users.service import active_user_ids_by_role

ENDED = (InterviewStatus.COMPLETED, InterviewStatus.CANCELLED)


def interview_scope(stmt, user: User):
    """`stmt` sélectionne depuis Interview. Un évaluateur opérationnel ne voit que SES entretiens."""
    linked = application_scope(select(Application.id).where(Application.id == Interview.application_id), user)
    stmt = stmt.where(exists(linked))
    if user.role == Role.OPERATIONAL_EVALUATOR:
        stmt = stmt.where(
            exists(select(InterviewEvaluator.interview_id).where(
                InterviewEvaluator.interview_id == Interview.id, InterviewEvaluator.evaluator_id == user.id))
        )
    return stmt


def get_visible_interview(session: Session, user: User, interview_id: uuid.UUID) -> Interview:
    interview = session.exec(interview_scope(select(Interview).where(Interview.id == interview_id), user)).first()
    if interview is None:
        raise NotFound("Entretien introuvable")
    return interview


def evaluators_of(session: Session, interview_id: uuid.UUID) -> list[User]:
    return list(session.exec(
        select(User).join(InterviewEvaluator, InterviewEvaluator.evaluator_id == User.id)
        .where(InterviewEvaluator.interview_id == interview_id).order_by(User.last_name)
    ))


def to_detail(session: Session, interview: Interview) -> InterviewDetail:
    return InterviewDetail(
        **InterviewRead.model_validate(interview).model_dump(),
        evaluators=[UserBrief.model_validate(u) for u in evaluators_of(session, interview.id)],
    )


def _candidate_account_id(session: Session, interview: Interview) -> uuid.UUID | None:
    """Compte du candidat de l'entretien, s'il en a un (sinon personne à notifier)."""
    app = session.get(Application, interview.application_id)
    cand = session.get(Candidate, app.candidate_id)
    account = account_of_candidate(session, cand) if cand else None
    return account.id if account and account.is_active else None


def _evaluator_ids(session: Session, interview_id: uuid.UUID) -> list[uuid.UUID]:
    return list(session.exec(select(InterviewEvaluator.evaluator_id)
                             .where(InterviewEvaluator.interview_id == interview_id)))


def _when(interview: Interview) -> str:
    return interview.scheduled_at.strftime("%d/%m/%Y à %H:%M (UTC%z)")


def _notify_participants(session: Session, actor: User, interview: Interview, event: str, title: str,
                         message: str) -> None:
    """Notifie le candidat (s'il a un compte) et les évaluateurs affectés."""
    recipients = [_candidate_account_id(session, interview), *_evaluator_ids(session, interview.id)]
    notify(session, recipients, event, title, message, "interview", interview.id, actor=actor)


def _check_evaluator(session: Session, evaluator_id: uuid.UUID) -> User:
    user = session.get(User, evaluator_id)
    if user is None or not user.is_active or user.role != Role.OPERATIONAL_EVALUATOR:
        raise BusinessRuleViolation("Chaque évaluateur doit être un évaluateur opérationnel actif",
                                    code="INVALID_EVALUATOR", details={"evaluator_id": str(evaluator_id)})
    return user


def create_interview(session: Session, coordinator: User, data: InterviewCreate) -> Interview:
    app = get_visible_application(session, coordinator, data.application_id)
    if app.status not in (ApplicationStatus.SHORTLISTED, ApplicationStatus.IN_EVALUATION):
        raise InvalidTransition(f"Seule une candidature présélectionnée peut être convoquée (statut : {app.status})")
    posting, _ = application_context(session, app)
    if posting.status in CLOSED_POSTING_STATUSES:
        raise InvalidTransition(f"Offre {posting.status}")
    evaluator_ids = list(dict.fromkeys(data.evaluator_ids))
    for eid in evaluator_ids:
        _check_evaluator(session, eid)
    interview = Interview(application_id=app.id, scheduled_at=data.scheduled_at, location=data.location,
                          notes=data.notes, status=InterviewStatus.PROPOSED)
    session.add(interview)
    session.flush()
    for eid in evaluator_ids:
        session.add(InterviewEvaluator(interview_id=interview.id, evaluator_id=eid))
    if app.status == ApplicationStatus.SHORTLISTED:
        set_status(session, coordinator, app, ApplicationStatus.IN_EVALUATION)
    record(session, coordinator, "interview.scheduled", "interview", interview.id,
           {"application_id": app.id, "scheduled_at": data.scheduled_at, "evaluators": evaluator_ids})
    session.flush()
    _notify_participants(session, coordinator, interview, "interview.proposed", "Entretien proposé",
                         f"Un entretien est proposé le {_when(interview)}.")
    session.commit()
    session.refresh(interview)
    return interview


def list_interviews(session: Session, user: User, params: PageParams, application_id: uuid.UUID | None,
                    status_filter: InterviewStatus | None, evaluator_id: uuid.UUID | None,
                    date_from: datetime | None, date_to: datetime | None):
    stmt = interview_scope(select(Interview), user)
    if application_id:
        stmt = stmt.where(Interview.application_id == application_id)
    if status_filter:
        stmt = stmt.where(Interview.status == status_filter)
    if evaluator_id:
        stmt = stmt.where(exists(select(InterviewEvaluator.interview_id).where(
            InterviewEvaluator.interview_id == Interview.id, InterviewEvaluator.evaluator_id == evaluator_id)))
    if date_from:
        stmt = stmt.where(Interview.scheduled_at >= date_from)
    if date_to:
        stmt = stmt.where(Interview.scheduled_at <= date_to)
    return paginate(session, stmt, params, order_by=Interview.scheduled_at)


def _active(interview: Interview) -> None:
    if interview.status in ENDED:
        raise InvalidTransition(f"Entretien terminé ({interview.status})")


def update_interview(session: Session, coordinator: User, interview_id: uuid.UUID, data: InterviewUpdate) -> Interview:
    interview = get_visible_interview(session, coordinator, interview_id)
    _active(interview)
    changes = data.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(interview, key, value)
    if "scheduled_at" in changes:
        interview.status = InterviewStatus.PROPOSED  # le candidat doit reconfirmer
    session.add(interview)
    record(session, coordinator, "interview.updated", "interview", interview.id, changes)
    if "scheduled_at" in changes:
        _notify_participants(session, coordinator, interview, "interview.proposed", "Nouvelle date d'entretien",
                             f"L'entretien est reprogrammé le {_when(interview)}. Merci de confirmer.")
    session.commit()
    session.refresh(interview)
    return interview


def add_evaluator(session: Session, coordinator: User, interview_id: uuid.UUID, evaluator_id: uuid.UUID) -> Interview:
    interview = get_visible_interview(session, coordinator, interview_id)
    _active(interview)
    _check_evaluator(session, evaluator_id)
    if session.get(InterviewEvaluator, (interview.id, evaluator_id)):
        raise Conflict("Cet évaluateur est déjà affecté à l'entretien", code="EVALUATOR_ALREADY_ASSIGNED")
    session.add(InterviewEvaluator(interview_id=interview.id, evaluator_id=evaluator_id))
    record(session, coordinator, "interview.evaluator_assigned", "interview", interview.id,
           {"evaluator_id": evaluator_id})
    notify(session, [evaluator_id], "interview.evaluator_assigned", "Affectation à un entretien",
           f"Vous êtes affecté(e) à un entretien prévu le {_when(interview)}.", "interview", interview.id,
           actor=coordinator)
    session.commit()
    return interview


def remove_evaluator(session: Session, coordinator: User, interview_id: uuid.UUID, evaluator_id: uuid.UUID) -> Interview:
    """Désistement d'un évaluateur (CDC p.8)."""
    interview = get_visible_interview(session, coordinator, interview_id)
    _active(interview)
    link = session.get(InterviewEvaluator, (interview.id, evaluator_id))
    if link is None:
        raise NotFound("Évaluateur non affecté à cet entretien")
    has_eval = session.exec(select(Evaluation.id).where(
        Evaluation.interview_id == interview.id, Evaluation.evaluator_id == evaluator_id)).first()
    if has_eval:
        raise Conflict("Cet évaluateur a déjà commencé son évaluation", code="EVALUATION_EXISTS")
    session.delete(link)
    record(session, coordinator, "interview.evaluator_removed", "interview", interview.id,
           {"evaluator_id": evaluator_id})
    notify(session, [evaluator_id], "interview.evaluator_removed", "Retrait d'un entretien",
           f"Vous n'êtes plus affecté(e) à l'entretien du {_when(interview)}.", "interview", interview.id,
           actor=coordinator)
    session.commit()
    return interview


def _is_candidate_owner(session: Session, user: User, interview: Interview) -> bool:
    if user.role != Role.CANDIDATE:
        return False
    app = session.get(Application, interview.application_id)
    cand = session.get(Candidate, app.candidate_id)
    return cand is not None and cand.email.lower() == user.email.lower()


def confirm(session: Session, user: User, interview_id: uuid.UUID) -> Interview:
    interview = get_visible_interview(session, user, interview_id)
    if user.role != Role.INTERNAL_EVALUATOR and not _is_candidate_owner(session, user, interview):
        raise Forbidden("Seul le candidat concerné ou l'évaluateur interne peut confirmer l'entretien")
    if interview.status != InterviewStatus.PROPOSED:
        raise InvalidTransition(f"Seul un entretien proposé peut être confirmé (statut : {interview.status})")
    interview.status = InterviewStatus.CONFIRMED
    session.add(interview)
    record(session, user, "interview.confirmed", "interview", interview.id)
    _notify_participants(session, user, interview, "interview.confirmed", "Entretien confirmé",
                         f"L'entretien du {_when(interview)} est confirmé.")
    session.commit()
    session.refresh(interview)
    return interview


def request_reschedule(session: Session, user: User, interview_id: uuid.UUID, reason: str,
                       preferred: str | None) -> Interview:
    interview = get_visible_interview(session, user, interview_id)
    if not _is_candidate_owner(session, user, interview):
        raise Forbidden("Seul le candidat concerné peut demander une autre date")
    if interview.status not in (InterviewStatus.PROPOSED, InterviewStatus.CONFIRMED):
        raise InvalidTransition(f"Report impossible au statut {interview.status}")
    interview.status = InterviewStatus.RESCHEDULE_REQUESTED
    stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    line = f"[{stamp}] Demande de report du candidat : {reason}" + (f" (souhait : {preferred})" if preferred else "")
    interview.notes = f"{interview.notes}\n{line}" if interview.notes else line
    session.add(interview)
    record(session, user, "interview.reschedule_requested", "interview", interview.id,
           {"reason": reason, "preferred_dates": preferred})
    # L'entretien ne mémorise pas son coordinateur : tous les évaluateurs internes actifs sont prévenus.
    notify(session, active_user_ids_by_role(session, Role.INTERNAL_EVALUATOR), "interview.reschedule_requested",
           "Demande de report", f"Le candidat demande le report de l'entretien du {_when(interview)}.",
           "interview", interview.id, actor=user)
    session.commit()
    session.refresh(interview)
    return interview


def complete(session: Session, user: User, interview_id: uuid.UUID) -> Interview:
    interview = get_visible_interview(session, user, interview_id)
    assigned = session.get(InterviewEvaluator, (interview.id, user.id)) is not None
    if user.role != Role.INTERNAL_EVALUATOR and not assigned:
        raise Forbidden("Seul l'évaluateur interne ou un évaluateur affecté peut clôturer l'entretien")
    if interview.status != InterviewStatus.CONFIRMED:
        raise InvalidTransition(f"Seul un entretien confirmé peut être marqué réalisé (statut : {interview.status})")
    interview.status = InterviewStatus.COMPLETED
    session.add(interview)
    record(session, user, "interview.completed", "interview", interview.id)
    session.commit()
    session.refresh(interview)
    return interview


def cancel(session: Session, coordinator: User, interview_id: uuid.UUID, reason: str) -> Interview:
    interview = get_visible_interview(session, coordinator, interview_id)
    _active(interview)
    interview.status = InterviewStatus.CANCELLED
    session.add(interview)
    record(session, coordinator, "interview.cancelled", "interview", interview.id, {"reason": reason})
    _notify_participants(session, coordinator, interview, "interview.cancelled", "Entretien annulé",
                         f"L'entretien du {_when(interview)} est annulé.")
    session.commit()
    session.refresh(interview)
    return interview
