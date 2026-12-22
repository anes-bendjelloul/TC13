"""Étape 9 du CDC : décision finale.

- La DRH enregistre la décision (decided_by). Le manager demandeur l'approuve (manager_approved_by).
- La décision n'est finale qu'avec les deux validations, y compris « ne retenir personne » (ERD §4).
- Une nouvelle décision de la DRH remplace la précédente non approuvée ; l'ancienne reste en historique.
- L'IA ne décide jamais : aucune décision n'est créée automatiquement à partir d'un score.
- La finalisation d'une embauche crée le profil employé dans la même transaction.
"""

import secrets
import uuid
from datetime import UTC, date, datetime

from sqlalchemy import func
from sqlmodel import Session, select

from app.core.access import (
    OWN_FILE_ROLES,
    account_of_candidate,
    application_context,
    application_scope,
    get_or_404,
    get_visible_application,
    get_visible_posting,
)
from app.core.enums import ApplicationStatus, DecisionType, EmploymentStatus, Role
from app.core.errors import BusinessRuleViolation, Conflict, Forbidden, InvalidTransition, NotFound
from app.core.pagination import PageParams, paginate
from app.core.security import unusable_password_hash
from app.db.models import Application, Candidate, Decision, Employee, JobPosting, Structure, User
from app.modules.applications.service import has_final_decision, set_status
from app.modules.audit.service import record
from app.modules.decisions.schemas import DecisionCreate, DecisionDetail, DecisionRead
from app.modules.notifications.service import notify


def _latest(session: Session, application_id: uuid.UUID) -> Decision | None:
    return session.exec(
        select(Decision).where(Decision.application_id == application_id)
        .order_by(Decision.decided_at.desc(), Decision.id.desc())
    ).first()


def to_detail(session: Session, decision: Decision, employee_id: uuid.UUID | None = None) -> DecisionDetail:
    latest = _latest(session, decision.application_id)
    if employee_id is None and decision.decision == DecisionType.HIRE and decision.manager_approved_at:
        emp = session.exec(select(Employee.id).where(Employee.application_id == decision.application_id)).first()
        employee_id = emp
    return DecisionDetail(
        **DecisionRead.model_validate(decision).model_dump(),
        is_final=decision.manager_approved_at is not None,
        is_current=latest is not None and latest.id == decision.id,
        employee_id=employee_id,
    )


def _hired_count(session: Session, recruitment_request_id: uuid.UUID) -> int:
    return session.exec(
        select(func.count(Decision.id))
        .join(Application, Application.id == Decision.application_id)
        .join(JobPosting, JobPosting.id == Application.job_posting_id)
        .where(JobPosting.recruitment_request_id == recruitment_request_id,
               Decision.decision == DecisionType.HIRE, Decision.manager_approved_at.is_not(None))
    ).one()


def _check_positions(session: Session, app: Application) -> None:
    _, req = application_context(session, app)
    if _hired_count(session, req.id) >= req.number_of_positions:
        raise BusinessRuleViolation(
            f"Tous les postes de la demande sont pourvus ({req.number_of_positions})", code="POSITIONS_FILLED"
        )


def _ensure_decidable(session: Session, app: Application) -> None:
    if app.status != ApplicationStatus.EVALUATED:
        raise InvalidTransition(
            f"La candidature doit avoir été transmise à la DRH (statut EVALUATED, actuel : {app.status})"
        )
    if has_final_decision(session, app.id):
        raise InvalidTransition("Une décision finale existe déjà pour cette candidature",
                                code="DECISION_ALREADY_FINAL")


def _candidate_name(session: Session, app: Application) -> str:
    cand = session.get(Candidate, app.candidate_id)
    return f"{cand.first_name} {cand.last_name}" if cand else "le candidat"


def record_decision(session: Session, hr: User, application_id: uuid.UUID, data: DecisionCreate) -> Decision:
    app = get_visible_application(session, hr, application_id)
    _ensure_decidable(session, app)
    if data.decision == DecisionType.HIRE:
        _check_positions(session, app)
    decision = Decision(application_id=app.id, decided_by=hr.id, decision=data.decision, reason=data.reason,
                        decided_at=datetime.now(UTC))
    session.add(decision)
    record(session, hr, "decision.recorded", "application", app.id,
           {"decision_id": decision.id, "decision": data.decision, "reason": data.reason})
    _, req = application_context(session, app)
    notify(session, [req.manager_id], "decision.approval_requested", "Décision à approuver",
           f"La DRH a enregistré une décision ({data.decision}) pour {_candidate_name(session, app)}. "
           "Votre approbation est nécessaire.", "decision", decision.id, actor=hr)
    session.commit()
    session.refresh(decision)
    return decision


def record_no_hire(session: Session, hr: User, posting_id: uuid.UUID, reason: str) -> list[Decision]:
    """« Ne retenir personne » : une décision NO_HIRE par candidature transmise à la DRH."""
    posting = get_visible_posting(session, hr, posting_id)
    apps = session.exec(select(Application).where(Application.job_posting_id == posting.id,
                                                  Application.status == ApplicationStatus.EVALUATED)).all()
    targets = [a for a in apps if not has_final_decision(session, a.id)]
    if not targets:
        raise InvalidTransition("Aucune candidature transmise à la DRH en attente de décision sur cette offre")
    now = datetime.now(UTC)
    decisions = [Decision(application_id=a.id, decided_by=hr.id, decision=DecisionType.NO_HIRE, reason=reason,
                          decided_at=now) for a in targets]
    session.add_all(decisions)
    for d in decisions:
        record(session, hr, "decision.recorded", "application", d.application_id,
               {"decision_id": d.id, "decision": DecisionType.NO_HIRE, "reason": reason})
    _, req = application_context(session, targets[0])
    notify(session, [req.manager_id], "decision.approval_requested", "Décisions à approuver",
           f"La DRH propose de ne retenir aucun candidat pour l'offre « {posting.title} » "
           f"({len(decisions)} décision(s)). Votre approbation est nécessaire.", "job_posting", posting.id, actor=hr)
    session.commit()
    for d in decisions:
        session.refresh(d)
    return decisions


def _new_employee_number(session: Session) -> str:
    while True:
        number = f"EMP-{date.today().year}-{secrets.token_hex(3).upper()}"
        if session.exec(select(Employee.id).where(Employee.employee_number == number)).first() is None:
            return number


def _create_employee(session: Session, actor: User, app: Application) -> Employee:
    """Décision équipe du 2026-12-21 : réutiliser le compte du candidat (CANDIDATE -> EMPLOYEE),
    sinon créer un compte EMPLOYEE désactivé, que la DRH activera.
    employees.candidate_id (ERD) ; le compte est rattaché au candidat par l'email."""
    posting, req = application_context(session, app)
    candidate = session.get(Candidate, app.candidate_id)
    if session.exec(select(Employee.id).where(Employee.candidate_id == candidate.id)).first():
        raise Conflict("Ce candidat a déjà un profil employé", code="EMPLOYEE_ALREADY_EXISTS")
    user = account_of_candidate(session, candidate)
    if user is not None and user.role not in OWN_FILE_ROLES:
        raise Conflict("Un compte du personnel utilise déjà l'email de ce candidat : la DRH doit régulariser",
                       code="EMAIL_ALREADY_USED")
    if user is not None:
        if user.role == Role.CANDIDATE:
            user.role = Role.EMPLOYEE
            session.add(user)
    else:
        user = User(first_name=candidate.first_name, last_name=candidate.last_name, email=candidate.email.lower(),
                    password_hash=unusable_password_hash(), role=Role.EMPLOYEE, is_active=False)
        session.add(user)
        session.flush()
    structure = session.get(Structure, req.structure_id)
    today = date.today()
    employee = Employee(
        candidate_id=candidate.id,
        application_id=app.id,
        employee_number=_new_employee_number(session),
        department=structure.name if structure else None,
        job_title=posting.title,
        hire_date=req.desired_start_date if req.desired_start_date and req.desired_start_date >= today else today,
        employment_status=EmploymentStatus.ACTIVE,
    )
    session.add(employee)
    record(session, actor, "employee.created", "employee", employee.id,
           {"application_id": app.id, "candidate_id": candidate.id, "user_id": user.id,
            "employee_number": employee.employee_number})
    return employee


def approve(session: Session, manager: User, decision_id: uuid.UUID) -> tuple[Decision, uuid.UUID | None]:
    decision = get_or_404(session, Decision, decision_id, "Décision")
    app = get_visible_application(session, manager, decision.application_id)  # périmètre du manager
    _, req = application_context(session, app)
    if req.manager_id != manager.id:
        raise Forbidden("Seul le manager demandeur peut approuver cette décision")
    if decision.manager_approved_at is not None:
        raise InvalidTransition("Décision déjà approuvée", code="DECISION_ALREADY_FINAL")
    latest = _latest(session, app.id)
    if latest.id != decision.id:
        raise InvalidTransition("Cette décision a été remplacée par une décision plus récente de la DRH",
                                code="DECISION_SUPERSEDED")
    _ensure_decidable(session, app)
    if decision.decision == DecisionType.HIRE:
        _check_positions(session, app)
    decision.manager_approved_by = manager.id
    decision.manager_approved_at = datetime.now(UTC)
    session.add(decision)
    employee_id = None
    if decision.decision == DecisionType.HIRE:
        set_status(session, manager, app, ApplicationStatus.HIRED, {"decision_id": decision.id})
        employee_id = _create_employee(session, manager, app).id
    else:
        set_status(session, manager, app, ApplicationStatus.NOT_SELECTED, {"decision_id": decision.id})
    record(session, manager, "decision.finalized", "application", app.id,
           {"decision_id": decision.id, "decision": decision.decision})
    posting = session.get(JobPosting, app.job_posting_id)
    notify(session, [decision.decided_by, posting.created_by if posting else None], "decision.finalized",
           "Décision finalisée", f"Le manager a approuvé la décision ({decision.decision}) pour "
           f"{_candidate_name(session, app)}.", "decision", decision.id, actor=manager)
    session.commit()  # validation + statut + employé + audit : tout ou rien
    session.refresh(decision)
    return decision, employee_id


def get_visible_decision(session: Session, user: User, decision_id: uuid.UUID) -> Decision:
    decision = get_or_404(session, Decision, decision_id, "Décision")
    if user.role not in (Role.HR, Role.MANAGER, Role.RECRUITER):
        raise NotFound("Décision introuvable")
    get_visible_application(session, user, decision.application_id)
    return decision


def history(session: Session, user: User, application_id: uuid.UUID) -> list[Decision]:
    if user.role not in (Role.HR, Role.MANAGER, Role.RECRUITER):
        raise Forbidden("Historique des décisions réservé à la DRH, au manager et au recruteur")
    app = get_visible_application(session, user, application_id)
    return list(session.exec(select(Decision).where(Decision.application_id == app.id)
                             .order_by(Decision.decided_at.desc(), Decision.id.desc())))


def list_decisions(session: Session, user: User, params: PageParams, pending_manager_approval: bool | None,
                   job_posting_id: uuid.UUID | None):
    if user.role not in (Role.HR, Role.MANAGER, Role.RECRUITER):
        raise Forbidden("Réservé à la DRH, au manager et au recruteur")
    apps = application_scope(select(Application.id), user)
    if job_posting_id:
        apps = apps.where(Application.job_posting_id == job_posting_id)
    stmt = select(Decision).where(Decision.application_id.in_(apps))
    if pending_manager_approval is True:
        stmt = stmt.where(Decision.manager_approved_at.is_(None))
    elif pending_manager_approval is False:
        stmt = stmt.where(Decision.manager_approved_at.is_not(None))
    return paginate(session, stmt, params, order_by=[Decision.decided_at.desc(), Decision.id])
