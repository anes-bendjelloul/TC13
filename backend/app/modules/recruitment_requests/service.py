"""Étapes 1-2 du CDC : expression du besoin (manager), examen (DRH).

Transitions :
    DRAFT -> SUBMITTED              (manager, au moins une compétence et des missions)
    SUBMITTED -> APPROVED|REJECTED  (DRH)
    SUBMITTED -> NEEDS_CLARIFICATION (DRH ; ce n'est PAS un refus, annexe entretien 3)
    NEEDS_CLARIFICATION -> SUBMITTED (manager, après correction)
    DRAFT|SUBMITTED|NEEDS_CLARIFICATION -> CANCELLED (manager)
"""

import uuid
from datetime import UTC, datetime

from sqlmodel import Session, select

from app.core.access import get_or_404, get_visible_request, request_scope
from app.core.enums import RequestStatus, Role
from app.core.errors import BusinessRuleViolation, Forbidden, InvalidTransition, NotFound
from app.core.pagination import PageParams, paginate
from app.db.models import JobSkill, RecruitmentRequest, Structure, User
from app.modules.audit.service import record
from app.modules.notifications.service import notify
from app.modules.recruitment_requests.schemas import (
    RequestCreate,
    RequestDetail,
    RequestRead,
    RequestUpdate,
    ReviewAction,
    SkillCreate,
    SkillRead,
    SkillUpdate,
)
from app.modules.users.service import active_user_ids_by_role

EDITABLE = (RequestStatus.DRAFT, RequestStatus.NEEDS_CLARIFICATION)

# BR-03 : une demande de précision n'est jamais présentée comme un refus.
_REVIEW_NOTIFICATIONS = {
    RequestStatus.APPROVED: ("recruitment_request.approved", "Demande approuvée",
                             "Votre demande « {title} » a été approuvée par la DRH."),
    RequestStatus.REJECTED: ("recruitment_request.rejected", "Demande refusée",
                             "Votre demande « {title} » a été refusée par la DRH. Consultez le commentaire."),
    RequestStatus.NEEDS_CLARIFICATION: ("recruitment_request.clarification_requested", "Précision demandée",
                                        "La DRH demande une précision sur « {title} ». Complétez puis resoumettez."),
}


def skills_of(session: Session, request_id: uuid.UUID) -> list[JobSkill]:
    return list(
        session.exec(select(JobSkill).where(JobSkill.recruitment_request_id == request_id).order_by(JobSkill.name))
    )


def to_detail(session: Session, req: RecruitmentRequest) -> RequestDetail:
    base = RequestRead.model_validate(req).model_dump()
    return RequestDetail(**base, skills=[SkillRead.model_validate(s) for s in skills_of(session, req.id)])


def _owned_editable(session: Session, user: User, request_id: uuid.UUID) -> RecruitmentRequest:
    req = get_visible_request(session, user, request_id)
    if req.manager_id != user.id:
        raise Forbidden("Seul le manager auteur peut modifier cette demande")
    if req.status not in EDITABLE:
        raise InvalidTransition(f"Demande non modifiable au statut {req.status}")
    return req


def create_request(session: Session, manager: User, data: RequestCreate) -> RecruitmentRequest:
    if session.get(Structure, data.structure_id) is None:
        raise BusinessRuleViolation("Structure introuvable")
    payload = data.model_dump(exclude={"skills"})
    req = RecruitmentRequest(**payload, manager_id=manager.id, status=RequestStatus.DRAFT)
    session.add(req)
    session.flush()  # insère la demande avant ses compétences (clé étrangère)
    for skill in data.skills:
        session.add(JobSkill(**skill.model_dump(), recruitment_request_id=req.id))
    record(session, manager, "recruitment_request.created", "recruitment_request", req.id,
           {"title": req.title, "skills": len(data.skills)})
    session.commit()
    session.refresh(req)
    return req


def list_requests(session: Session, user: User, params: PageParams, status_filter: RequestStatus | None,
                  structure_id: uuid.UUID | None):
    stmt = request_scope(select(RecruitmentRequest), user)
    if status_filter:
        stmt = stmt.where(RecruitmentRequest.status == status_filter)
    if structure_id:
        stmt = stmt.where(RecruitmentRequest.structure_id == structure_id)
    return paginate(session, stmt, params, order_by=RecruitmentRequest.created_at.desc())


def update_request(session: Session, manager: User, request_id: uuid.UUID, data: RequestUpdate) -> RecruitmentRequest:
    req = _owned_editable(session, manager, request_id)
    changes = data.model_dump(exclude_unset=True)
    if "structure_id" in changes and session.get(Structure, changes["structure_id"]) is None:
        raise BusinessRuleViolation("Structure introuvable")
    for key, value in changes.items():
        setattr(req, key, value)
    session.add(req)
    record(session, manager, "recruitment_request.updated", "recruitment_request", req.id, changes)
    session.commit()
    session.refresh(req)
    return req


def submit_request(session: Session, manager: User, request_id: uuid.UUID) -> RecruitmentRequest:
    req = _owned_editable(session, manager, request_id)
    missing = []
    if not skills_of(session, req.id):
        missing.append("au moins une compétence")
    if not req.missions and not (req.responsibilities and req.responsibilities.strip()):
        missing.append("les missions ou responsabilités")
    if missing:
        # CDC étape 1 : le manager précise les missions, les compétences et le nombre de postes.
        raise BusinessRuleViolation("Demande incomplète : " + ", ".join(missing), code="INCOMPLETE_REQUEST")
    previous = req.status
    req.status = RequestStatus.SUBMITTED
    session.add(req)
    record(session, manager, "recruitment_request.submitted", "recruitment_request", req.id, {"from": previous})
    notify(session, active_user_ids_by_role(session, Role.HR), "recruitment_request.submitted",
           "Nouvelle demande de recrutement", f"La demande « {req.title} » attend votre examen.",
           "recruitment_request", req.id, actor=manager)
    session.commit()
    session.refresh(req)
    return req


def cancel_request(session: Session, manager: User, request_id: uuid.UUID) -> RecruitmentRequest:
    req = get_visible_request(session, manager, request_id)
    if req.manager_id != manager.id:
        raise Forbidden("Seul le manager auteur peut annuler cette demande")
    if req.status not in (*EDITABLE, RequestStatus.SUBMITTED):
        raise InvalidTransition(f"Impossible d'annuler une demande au statut {req.status}")
    req.status = RequestStatus.CANCELLED
    session.add(req)
    record(session, manager, "recruitment_request.cancelled", "recruitment_request", req.id)
    session.commit()
    session.refresh(req)
    return req


def review_request(session: Session, hr: User, request_id: uuid.UUID, data: ReviewAction) -> RecruitmentRequest:
    req = get_visible_request(session, hr, request_id)
    if req.status != RequestStatus.SUBMITTED:
        raise InvalidTransition(f"Seule une demande soumise peut être examinée (statut actuel : {req.status})")
    new_status = {
        "APPROVE": RequestStatus.APPROVED,
        "REJECT": RequestStatus.REJECTED,
        "REQUEST_CLARIFICATION": RequestStatus.NEEDS_CLARIFICATION,
    }[data.action]
    req.status = new_status
    req.hr_comment = data.comment
    if new_status in (RequestStatus.APPROVED, RequestStatus.REJECTED):
        req.decided_by = hr.id
        req.decision_date = datetime.now(UTC)
    session.add(req)
    record(session, hr, f"recruitment_request.{new_status.lower()}", "recruitment_request", req.id,
           {"comment": data.comment})
    event, title, message = _REVIEW_NOTIFICATIONS[new_status]
    notify(session, [req.manager_id], event, title, message.format(title=req.title), "recruitment_request", req.id,
           actor=hr)
    session.commit()
    session.refresh(req)
    return req


# -------------------------------------------------------------- compétences
def add_skill(session: Session, manager: User, request_id: uuid.UUID, data: SkillCreate) -> JobSkill:
    req = _owned_editable(session, manager, request_id)
    skill = JobSkill(**data.model_dump(), recruitment_request_id=req.id)
    session.add(skill)
    record(session, manager, "job_skill.created", "recruitment_request", req.id, {"skill": data.name})
    session.commit()
    session.refresh(skill)
    return skill


def _skill_of(session: Session, req: RecruitmentRequest, skill_id: uuid.UUID) -> JobSkill:
    skill = get_or_404(session, JobSkill, skill_id, "Compétence")
    if skill.recruitment_request_id != req.id:
        raise NotFound("Compétence introuvable")
    return skill


def update_skill(session: Session, manager: User, request_id: uuid.UUID, skill_id: uuid.UUID,
                 data: SkillUpdate) -> JobSkill:
    req = _owned_editable(session, manager, request_id)
    skill = _skill_of(session, req, skill_id)
    changes = data.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(skill, key, value)
    session.add(skill)
    record(session, manager, "job_skill.updated", "recruitment_request", req.id, {"skill_id": skill.id, **changes})
    session.commit()
    session.refresh(skill)
    return skill


def delete_skill(session: Session, manager: User, request_id: uuid.UUID, skill_id: uuid.UUID) -> None:
    req = _owned_editable(session, manager, request_id)
    skill = _skill_of(session, req, skill_id)
    session.delete(skill)
    record(session, manager, "job_skill.deleted", "recruitment_request", req.id, {"skill": skill.name})
    session.commit()
