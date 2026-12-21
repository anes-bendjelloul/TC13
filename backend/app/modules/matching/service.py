"""Résultats du matching IA, historisés : chaque évaluation crée une nouvelle ligne.
Aucune ligne n'est jamais écrasée, et le score ne modifie aucun statut."""

import uuid

from sqlalchemy.dialects.postgresql import distinct_on
from sqlmodel import Session, select

from app.core.access import get_visible_application, get_visible_posting
from app.core.enums import Role
from app.core.errors import Forbidden, InvalidTransition
from app.db.models import Application, ApplicationMatchAssessment, Candidate, User
from app.modules.applications.service import FINAL_STATUSES
from app.modules.audit.service import record
from app.modules.job_postings.service import criteria_of
from app.modules.matching.schemas import MatchAssessmentCreate, Ranking, RankingItem

READERS = (Role.HR, Role.RECRUITER, Role.MANAGER)


def _snapshot(session: Session, posting_id: uuid.UUID) -> list[dict]:
    return [
        {
            "criterion_id": str(c.id),
            "value": c.value,
            "category": c.category,
            "synonyms": c.synonyms or [],
            "is_mandatory": c.is_mandatory,
            "weight": c.weight,
            "minimum_level": c.minimum_level,
            "min_score": c.min_score,
        }
        for c in criteria_of(session, posting_id)
    ]


def create_assessment(session: Session, recruiter: User, application_id: uuid.UUID,
                      data: MatchAssessmentCreate) -> ApplicationMatchAssessment:
    app = get_visible_application(session, recruiter, application_id)
    if app.status in FINAL_STATUSES:
        raise InvalidTransition(f"Candidature clôturée ({app.status})")
    assessment = ApplicationMatchAssessment(
        application_id=app.id,
        score=data.score,
        scoring_version=data.scoring_version,
        criteria_snapshot=data.criteria_snapshot if data.criteria_snapshot is not None
        else _snapshot(session, app.job_posting_id),
        explanation=data.explanation,
    )
    session.add(assessment)
    record(session, recruiter, "match_assessment.created", "application", app.id,
           {"score": data.score, "scoring_version": data.scoring_version})
    session.commit()
    session.refresh(assessment)
    return assessment


def _ensure_reader(user: User) -> None:
    if user.role not in READERS:
        raise Forbidden("Les scores de matching sont réservés à la DRH, au recruteur et au manager demandeur")


def history(session: Session, user: User, application_id: uuid.UUID) -> list[ApplicationMatchAssessment]:
    _ensure_reader(user)
    app = get_visible_application(session, user, application_id)
    return list(
        session.exec(
            select(ApplicationMatchAssessment)
            .where(ApplicationMatchAssessment.application_id == app.id)
            .order_by(ApplicationMatchAssessment.created_at.desc())
        )
    )


def ranking(session: Session, user: User, posting_id: uuid.UUID) -> Ranking:
    """Aide à la présélection de centaines de CV (CDC p.8). Indicatif uniquement."""
    _ensure_reader(user)
    posting = get_visible_posting(session, user, posting_id)
    rows = session.exec(
        select(Application, Candidate)
        .join(Candidate, Candidate.id == Application.candidate_id)
        .where(Application.job_posting_id == posting.id)
    ).all()
    latest_stmt = (
        select(ApplicationMatchAssessment)
        .join(Application, Application.id == ApplicationMatchAssessment.application_id)
        .where(Application.job_posting_id == posting.id)
        .ext(distinct_on(ApplicationMatchAssessment.application_id))
        .order_by(ApplicationMatchAssessment.application_id, ApplicationMatchAssessment.created_at.desc())
    )
    latest = {a.application_id: a for a in session.exec(latest_stmt)}
    items = []
    for app, cand in rows:
        a = latest.get(app.id)
        items.append(
            RankingItem(
                application_id=app.id,
                candidate_id=cand.id,
                candidate_name=f"{cand.first_name} {cand.last_name}",
                status=app.status,
                score=a.score if a else None,
                scoring_version=a.scoring_version if a else None,
                assessed_at=a.created_at if a else None,
            )
        )
    items.sort(key=lambda i: (i.score is None, -(i.score or 0), i.candidate_name))
    return Ranking(job_posting_id=posting.id, items=items)
