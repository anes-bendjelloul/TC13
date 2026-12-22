"""Étapes 3-4 du CDC et ERD §4 (AHP).

Offre :
    DRAFT -> PENDING_APPROVAL (recruteur : au moins un critère et un canal de diffusion)
    PENDING_APPROVAL -> PUBLISHED (DRH ; les poids AHP doivent être validés)
    PENDING_APPROVAL -> DRAFT (DRH demande des modifications)
    PUBLISHED -> CLOSED ; DRAFT|PENDING_APPROVAL -> CANCELLED
Critères / AHP :
    - toute modification des critères efface la matrice AHP et la validation des poids ;
    - tout est verrouillé dès le premier criterion_score ;
    - la DRH valide les poids seulement si CR <= 0,10.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import exists
from sqlmodel import Session, select

from app.core.access import get_or_404, get_visible_posting, posting_scope
from app.core.enums import JobPostingStatus, RequestStatus, Role, SkillCategory
from app.core.errors import BusinessRuleViolation, Forbidden, InvalidTransition, NotFound
from app.core.pagination import PageParams, paginate
from app.db.models import CriterionScore, JobCriterion, JobPosting, JobSkill, RecruitmentRequest, User
from app.modules.audit.service import record
from app.modules.job_postings import ahp
from app.modules.job_postings.schemas import (
    AHPInput,
    AHPRead,
    CriterionCreate,
    CriterionRead,
    CriterionUpdate,
    PostingCreate,
    PostingDetail,
    PostingRead,
    PostingReview,
    PostingUpdate,
)
from app.modules.notifications.service import notify
from app.modules.users.service import active_user_ids_by_role

INACTIVE = (JobPostingStatus.CLOSED, JobPostingStatus.CANCELLED)


# ------------------------------------------------------------------ helpers
def criteria_of(session: Session, posting_id: uuid.UUID) -> list[JobCriterion]:
    stmt = (
        select(JobCriterion)
        .where(JobCriterion.job_posting_id == posting_id)
        .order_by(JobCriterion.is_mandatory.desc(), JobCriterion.created_at, JobCriterion.id)
    )
    return list(session.exec(stmt))


def is_locked(session: Session, posting_id: uuid.UUID) -> bool:
    stmt = select(
        exists(
            select(CriterionScore.id)
            .join(JobCriterion, JobCriterion.id == CriterionScore.criterion_id)
            .where(JobCriterion.job_posting_id == posting_id)
        )
    )
    return bool(session.exec(stmt).one())


def to_detail(session: Session, posting: JobPosting) -> PostingDetail:
    base = PostingRead.model_validate(posting).model_dump()
    return PostingDetail(
        **base,
        criteria=[CriterionRead.model_validate(c) for c in criteria_of(session, posting.id)],
        ahp=posting.ahp_matrix,
        locked=is_locked(session, posting.id),
    )


def _request_of(session: Session, posting: JobPosting) -> RecruitmentRequest:
    return session.get(RecruitmentRequest, posting.recruitment_request_id)


def _reset_weights(session: Session, posting: JobPosting) -> None:
    """Après une modification des critères, la matrice AHP n'est plus valable."""
    posting.ahp_matrix = None
    posting.weights_validated_by = None
    posting.weights_validated_at = None
    for c in criteria_of(session, posting.id):
        c.weight = None
        session.add(c)


def _ensure_criteria_editable(session: Session, posting: JobPosting) -> None:
    if posting.status in INACTIVE:
        raise InvalidTransition(f"Offre {posting.status} : critères non modifiables")
    if is_locked(session, posting.id):
        raise InvalidTransition("Critères, poids et seuils sont verrouillés depuis le premier score",
                                code="CRITERIA_LOCKED")


# ------------------------------------------------------------------- offres
def create_posting(session: Session, recruiter: User, data: PostingCreate) -> JobPosting:
    req = session.get(RecruitmentRequest, data.recruitment_request_id)
    if req is None:
        raise NotFound("Demande de recrutement introuvable")
    if req.status != RequestStatus.APPROVED:
        raise InvalidTransition("Une offre ne peut être créée qu'à partir d'une demande approuvée par la DRH")
    posting = JobPosting(
        recruitment_request_id=req.id,
        created_by=recruiter.id,
        title=data.title or req.title,
        description=data.description,
        responsibilities=data.responsibilities if data.responsibilities is not None else req.responsibilities,
        location=data.location,
        contract_type=data.contract_type or req.contract_type,
        required_documents=[d.value for d in data.required_documents],
        distribution_channels=[c.value for c in data.distribution_channels],
        closing_date=data.closing_date,
        status=JobPostingStatus.DRAFT,
        version=1,
    )
    session.add(posting)
    record(session, recruiter, "job_posting.created", "job_posting", posting.id,
           {"recruitment_request_id": req.id})
    session.commit()
    session.refresh(posting)
    return posting


def list_postings(session: Session, user: User, params: PageParams, status_filter: JobPostingStatus | None,
                  recruitment_request_id: uuid.UUID | None, search: str | None):
    stmt = posting_scope(select(JobPosting), user)
    if status_filter:
        stmt = stmt.where(JobPosting.status == status_filter)
    if recruitment_request_id:
        stmt = stmt.where(JobPosting.recruitment_request_id == recruitment_request_id)
    if search:
        stmt = stmt.where(JobPosting.title.ilike(f"%{search}%"))
    return paginate(session, stmt, params, order_by=JobPosting.created_at.desc())


def update_posting(session: Session, recruiter: User, posting_id: uuid.UUID, data: PostingUpdate) -> JobPosting:
    posting = get_visible_posting(session, recruiter, posting_id)
    if posting.status != JobPostingStatus.DRAFT:
        raise InvalidTransition("Seule une offre en brouillon (DRAFT) est modifiable")
    changes = data.model_dump(exclude_unset=True, mode="json")
    for key, value in changes.items():
        setattr(posting, key, value)
    posting.version += 1
    session.add(posting)
    record(session, recruiter, "job_posting.updated", "job_posting", posting.id,
           {"version": posting.version, **changes})
    session.commit()
    session.refresh(posting)
    return posting


def submit_posting(session: Session, recruiter: User, posting_id: uuid.UUID) -> JobPosting:
    posting = get_visible_posting(session, recruiter, posting_id)
    if posting.status != JobPostingStatus.DRAFT:
        raise InvalidTransition(f"Impossible de soumettre une offre au statut {posting.status}")
    missing = []
    if not criteria_of(session, posting.id):
        missing.append("au moins un critère d'évaluation")
    if not posting.distribution_channels:
        missing.append("au moins un canal de diffusion (stratégie de recherche)")
    if missing:
        raise BusinessRuleViolation("Offre incomplète : " + ", ".join(missing), code="INCOMPLETE_POSTING")
    posting.status = JobPostingStatus.PENDING_APPROVAL
    session.add(posting)
    record(session, recruiter, "job_posting.submitted", "job_posting", posting.id)
    notify(session, active_user_ids_by_role(session, Role.HR), "job_posting.submitted", "Offre à valider",
           f"L'offre « {posting.title} » attend votre validation.", "job_posting", posting.id, actor=recruiter)
    session.commit()
    session.refresh(posting)
    return posting


def review_posting(session: Session, hr: User, posting_id: uuid.UUID, data: PostingReview) -> JobPosting:
    posting = get_visible_posting(session, hr, posting_id)
    if posting.status != JobPostingStatus.PENDING_APPROVAL:
        raise InvalidTransition(f"Seule une offre en attente de validation peut être examinée ({posting.status})")
    if data.action == "APPROVE":
        if posting.weights_validated_at is None:
            raise BusinessRuleViolation("Les poids AHP des critères doivent être validés avant la publication",
                                        code="WEIGHTS_NOT_VALIDATED")
        posting.status = JobPostingStatus.PUBLISHED
        posting.approved_by = hr.id
        action = "job_posting.approved"
    else:
        posting.status = JobPostingStatus.DRAFT
        action = "job_posting.changes_requested"
    session.add(posting)
    record(session, hr, action, "job_posting", posting.id, {"comment": data.comment})
    if data.action == "APPROVE":
        title, message = "Offre publiée", f"L'offre « {posting.title} » a été validée et publiée."
    else:
        title = "Modifications demandées"
        message = f"La DRH demande des modifications sur l'offre « {posting.title} »."
    notify(session, [posting.created_by], action, title, message, "job_posting", posting.id, actor=hr)
    session.commit()
    session.refresh(posting)
    return posting


def close_posting(session: Session, user: User, posting_id: uuid.UUID) -> JobPosting:
    posting = get_visible_posting(session, user, posting_id)
    if posting.status != JobPostingStatus.PUBLISHED:
        raise InvalidTransition("Seule une offre publiée peut être clôturée")
    posting.status = JobPostingStatus.CLOSED
    session.add(posting)
    record(session, user, "job_posting.closed", "job_posting", posting.id)
    session.commit()
    session.refresh(posting)
    return posting


def cancel_posting(session: Session, user: User, posting_id: uuid.UUID) -> JobPosting:
    posting = get_visible_posting(session, user, posting_id)
    if posting.status not in (JobPostingStatus.DRAFT, JobPostingStatus.PENDING_APPROVAL):
        raise InvalidTransition("Seule une offre non publiée peut être annulée")
    posting.status = JobPostingStatus.CANCELLED
    session.add(posting)
    record(session, user, "job_posting.cancelled", "job_posting", posting.id)
    session.commit()
    session.refresh(posting)
    return posting


# ----------------------------------------------------------------- critères
def _check_requirement(session: Session, posting: JobPosting, requirement_id: uuid.UUID | None) -> None:
    if requirement_id is None:
        return
    skill = session.get(JobSkill, requirement_id)
    if skill is None or skill.recruitment_request_id != posting.recruitment_request_id:
        raise BusinessRuleViolation("La compétence doit appartenir à la demande de recrutement de cette offre")


def add_criterion(session: Session, recruiter: User, posting_id: uuid.UUID, data: CriterionCreate) -> JobCriterion:
    posting = get_visible_posting(session, recruiter, posting_id)
    _ensure_criteria_editable(session, posting)
    _check_requirement(session, posting, data.requirement_id)
    _reset_weights(session, posting)
    criterion = JobCriterion(**data.model_dump(), job_posting_id=posting.id)
    session.add(criterion)
    posting.version += 1
    session.add(posting)
    record(session, recruiter, "job_criterion.created", "job_posting", posting.id,
           {"criterion_id": criterion.id, "value": data.value})
    session.commit()
    session.refresh(criterion)
    return criterion


def criteria_from_skills(session: Session, recruiter: User, posting_id: uuid.UUID) -> list[JobCriterion]:
    """Transforme les job_skills de la demande en critères (ERD §4).
    Les compétences déjà converties (même requirement_id) sont ignorées."""
    posting = get_visible_posting(session, recruiter, posting_id)
    _ensure_criteria_editable(session, posting)
    existing = {c.requirement_id for c in criteria_of(session, posting.id) if c.requirement_id}
    skills = session.exec(
        select(JobSkill).where(JobSkill.recruitment_request_id == posting.recruitment_request_id)
    ).all()
    created = []
    for skill in skills:
        if skill.id in existing:
            continue
        created.append(
            JobCriterion(
                job_posting_id=posting.id,
                requirement_id=skill.id,
                category=skill.family,
                value=skill.name,
                synonyms=[],
                is_mandatory=skill.category == SkillCategory.MUST_HAVE,
                minimum_level=skill.required_level,
            )
        )
    if created:
        _reset_weights(session, posting)
        session.add_all(created)
        posting.version += 1
        session.add(posting)
        record(session, recruiter, "job_criteria.generated_from_skills", "job_posting", posting.id,
               {"created": len(created)})
        session.commit()
    return criteria_of(session, posting.id)


def _criterion_of(session: Session, posting: JobPosting, criterion_id: uuid.UUID) -> JobCriterion:
    criterion = get_or_404(session, JobCriterion, criterion_id, "Critère")
    if criterion.job_posting_id != posting.id:
        raise NotFound("Critère introuvable")
    return criterion


def update_criterion(session: Session, recruiter: User, posting_id: uuid.UUID, criterion_id: uuid.UUID,
                     data: CriterionUpdate) -> JobCriterion:
    posting = get_visible_posting(session, recruiter, posting_id)
    criterion = _criterion_of(session, posting, criterion_id)
    _ensure_criteria_editable(session, posting)
    changes = data.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(criterion, key, value)
    session.add(criterion)
    posting.version += 1
    session.add(posting)
    record(session, recruiter, "job_criterion.updated", "job_posting", posting.id,
           {"criterion_id": criterion.id, **changes})
    session.commit()
    session.refresh(criterion)
    return criterion


def delete_criterion(session: Session, recruiter: User, posting_id: uuid.UUID, criterion_id: uuid.UUID) -> None:
    posting = get_visible_posting(session, recruiter, posting_id)
    criterion = _criterion_of(session, posting, criterion_id)
    _ensure_criteria_editable(session, posting)
    _reset_weights(session, posting)
    session.delete(criterion)
    posting.version += 1
    session.add(posting)
    record(session, recruiter, "job_criterion.deleted", "job_posting", posting.id,
           {"criterion_id": criterion.id, "value": criterion.value})
    session.commit()


# ---------------------------------------------------------------------- AHP
def ahp_read(session: Session, posting: JobPosting) -> AHPRead:
    data = posting.ahp_matrix
    if not data:
        raise NotFound("Aucune matrice AHP pour cette offre")
    return AHPRead(
        criteria_ids=data["criteria_ids"],
        matrix=data["matrix"],
        weights=data["weights"],
        lambda_max=data["lambda_max"],
        consistency_index=data["consistency_index"],
        consistency_ratio=data["consistency_ratio"],
        is_consistent=data["consistency_ratio"] <= ahp.CR_THRESHOLD,
        validated=posting.weights_validated_at is not None,
        weights_validated_by=posting.weights_validated_by,
        weights_validated_at=posting.weights_validated_at,
        locked=is_locked(session, posting.id),
    )


def set_ahp(session: Session, manager: User, posting_id: uuid.UUID, data: AHPInput) -> AHPRead:
    posting = get_visible_posting(session, manager, posting_id)
    if _request_of(session, posting).manager_id != manager.id:
        raise Forbidden("Seul le manager demandeur saisit les comparaisons AHP")
    _ensure_criteria_editable(session, posting)
    criteria = criteria_of(session, posting.id)
    by_id = {c.id: c for c in criteria}
    if len(set(data.criteria_ids)) != len(data.criteria_ids) or set(data.criteria_ids) != set(by_id):
        raise BusinessRuleViolation("criteria_ids doit contenir chaque critère de l'offre exactement une fois",
                                    code="AHP_CRITERIA_MISMATCH")
    try:
        if len(data.matrix) != len(data.criteria_ids):
            raise ahp.AHPError("La taille de la matrice doit égaler le nombre de critères")
        result = ahp.compute(data.matrix)
    except ahp.AHPError as exc:
        raise BusinessRuleViolation(str(exc), code="AHP_INVALID_MATRIX") from None
    weights = {}
    for cid, weight in zip(data.criteria_ids, result.weights, strict=True):
        by_id[cid].weight = weight
        session.add(by_id[cid])
        weights[str(cid)] = weight
    posting.ahp_matrix = {
        "criteria_ids": [str(c) for c in data.criteria_ids],
        "matrix": data.matrix,
        "weights": weights,
        "lambda_max": result.lambda_max,
        "consistency_index": result.consistency_index,
        "consistency_ratio": result.consistency_ratio,
        "set_by": str(manager.id),
        "computed_at": datetime.now(UTC).isoformat(),
    }
    posting.weights_validated_by = None
    posting.weights_validated_at = None
    session.add(posting)
    record(session, manager, "job_posting.ahp_set", "job_posting", posting.id,
           {"consistency_ratio": result.consistency_ratio, "weights": weights})
    session.commit()
    session.refresh(posting)
    return ahp_read(session, posting)


def validate_weights(session: Session, hr: User, posting_id: uuid.UUID) -> AHPRead:
    posting = get_visible_posting(session, hr, posting_id)
    if posting.status in INACTIVE:
        raise InvalidTransition(f"Offre {posting.status}")
    if not posting.ahp_matrix:
        raise BusinessRuleViolation("Le manager n'a pas encore saisi les comparaisons AHP", code="AHP_MISSING")
    if posting.weights_validated_at is not None:
        raise InvalidTransition("Les poids sont déjà validés")
    cr = posting.ahp_matrix["consistency_ratio"]
    if cr > ahp.CR_THRESHOLD:
        raise BusinessRuleViolation(
            f"Comparaisons incohérentes (CR = {cr:.3f} > {ahp.CR_THRESHOLD}) : le manager doit les revoir",
            code="AHP_INCONSISTENT",
        )
    posting.weights_validated_by = hr.id
    posting.weights_validated_at = datetime.now(UTC)
    session.add(posting)
    record(session, hr, "job_posting.weights_validated", "job_posting", posting.id, {"consistency_ratio": cr})
    session.commit()
    session.refresh(posting)
    return ahp_read(session, posting)
