"""Étapes 7-8 du CDC et ERD §4-5 : évaluations, scores par critère, synthèse."""

import uuid
from dataclasses import asdict
from datetime import UTC, datetime

from sqlmodel import Session, select

from app.core.access import application_context, get_or_404, get_visible_application, is_assigned_evaluator
from app.core.enums import ApplicationStatus, InterviewStatus, Role
from app.core.errors import BusinessRuleViolation, Conflict, Forbidden, InvalidTransition, NotFound
from app.db.models import (
    Application,
    ApplicationMatchAssessment,
    CriterionScore,
    Evaluation,
    Interview,
    InterviewEvaluator,
    User,
)
from app.modules.applications.service import has_final_decision
from app.modules.audit.service import record
from app.modules.evaluations import synthesis as syn
from app.modules.evaluations.schemas import (
    CriterionScoreBatch,
    CriterionScoreUpdate,
    EvaluationCreate,
    EvaluationUpdate,
    EvaluationSummary,
    Synthesis,
)
from app.modules.interviews.service import get_visible_interview
from app.modules.job_postings.service import criteria_of

# Rôles qui lisent toutes les évaluations d'un dossier de leur périmètre
FULL_READERS = (Role.HR, Role.RECRUITER, Role.MANAGER, Role.INTERNAL_EVALUATOR)
SYNTHESIS_READERS = (Role.HR, Role.RECRUITER, Role.MANAGER)
SCORING_STATUSES = (ApplicationStatus.IN_EVALUATION, ApplicationStatus.EVALUATED)


# ------------------------------------------------------------- évaluations
def create_evaluation(session: Session, evaluator: User, interview_id: uuid.UUID, data: EvaluationCreate) -> Evaluation:
    interview = get_visible_interview(session, evaluator, interview_id)
    if session.get(InterviewEvaluator, (interview.id, evaluator.id)) is None:
        raise Forbidden("Seul un évaluateur affecté à cet entretien peut l'évaluer")
    if interview.status != InterviewStatus.COMPLETED:
        raise InvalidTransition("L'entretien doit être marqué réalisé avant l'évaluation")
    exists_already = session.exec(select(Evaluation.id).where(
        Evaluation.interview_id == interview.id, Evaluation.evaluator_id == evaluator.id)).first()
    if exists_already:
        raise Conflict("Vous avez déjà une évaluation pour cet entretien", code="DUPLICATE_EVALUATION")
    evaluation = Evaluation(interview_id=interview.id, evaluator_id=evaluator.id,
                            **data.model_dump(exclude={"submit"}))
    if data.submit:
        _check_submittable(evaluation)
        evaluation.submitted_at = datetime.now(UTC)
    session.add(evaluation)
    record(session, evaluator, "evaluation.submitted" if data.submit else "evaluation.created", "evaluation",
           evaluation.id, {"interview_id": interview.id})
    session.commit()
    session.refresh(evaluation)
    return evaluation


def _check_submittable(evaluation: Evaluation) -> None:
    if evaluation.overall_score is None or evaluation.recommendation is None:
        raise BusinessRuleViolation("La note générale et la recommandation sont obligatoires pour soumettre",
                                    code="INCOMPLETE_EVALUATION")


def get_visible_evaluation(session: Session, user: User, evaluation_id: uuid.UUID) -> Evaluation:
    evaluation = get_or_404(session, Evaluation, evaluation_id, "Évaluation")
    if evaluation.evaluator_id == user.id:
        return evaluation
    if user.role in FULL_READERS:
        get_visible_interview(session, user, evaluation.interview_id)  # vérifie le périmètre
        return evaluation
    raise NotFound("Évaluation introuvable")


def list_for_interview(session: Session, user: User, interview_id: uuid.UUID) -> list[Evaluation]:
    interview = get_visible_interview(session, user, interview_id)
    if user.role == Role.CANDIDATE:
        raise Forbidden("Les évaluations ne sont pas accessibles aux candidats")
    stmt = select(Evaluation).where(Evaluation.interview_id == interview.id)
    if user.role not in FULL_READERS:
        stmt = stmt.where(Evaluation.evaluator_id == user.id)  # un évaluateur ne voit que la sienne
    return list(session.exec(stmt.order_by(Evaluation.created_at)))


def _own_draft(session: Session, user: User, evaluation_id: uuid.UUID) -> Evaluation:
    evaluation = get_visible_evaluation(session, user, evaluation_id)
    if evaluation.evaluator_id != user.id:
        raise Forbidden("Seul l'auteur peut modifier son évaluation")
    if evaluation.submitted_at is not None:
        raise InvalidTransition("Une évaluation soumise n'est plus modifiable")
    return evaluation


def update_evaluation(session: Session, user: User, evaluation_id: uuid.UUID, data: EvaluationUpdate) -> Evaluation:
    evaluation = _own_draft(session, user, evaluation_id)
    changes = data.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(evaluation, key, value)
    session.add(evaluation)
    record(session, user, "evaluation.updated", "evaluation", evaluation.id, changes)
    session.commit()
    session.refresh(evaluation)
    return evaluation


def submit_evaluation(session: Session, user: User, evaluation_id: uuid.UUID) -> Evaluation:
    evaluation = _own_draft(session, user, evaluation_id)
    _check_submittable(evaluation)
    evaluation.submitted_at = datetime.now(UTC)
    session.add(evaluation)
    record(session, user, "evaluation.submitted", "evaluation", evaluation.id)
    session.commit()
    session.refresh(evaluation)
    return evaluation


# ------------------------------------------------------- scores par critère
def _ensure_can_score(session: Session, user: User, app: Application) -> None:
    """ERD §5 : seuls les évaluateurs affectés et le manager demandeur notent une candidature."""
    posting, req = application_context(session, app)
    if user.role == Role.MANAGER:
        if req.manager_id != user.id:
            raise Forbidden("Seul le manager demandeur peut noter cette candidature")
    elif not is_assigned_evaluator(session, user.id, app.id):
        raise Forbidden("Seuls les évaluateurs affectés et le manager demandeur peuvent noter")
    if app.status not in SCORING_STATUSES:
        raise InvalidTransition(f"Candidature non évaluable au statut {app.status}")
    if has_final_decision(session, app.id):
        raise InvalidTransition("Une décision finale a été enregistrée : scores figés")
    if posting.weights_validated_at is None:
        raise BusinessRuleViolation("Les poids des critères doivent être validés par la DRH avant toute notation",
                                    code="WEIGHTS_NOT_VALIDATED")


def add_scores(session: Session, user: User, application_id: uuid.UUID, data: CriterionScoreBatch) -> list[CriterionScore]:
    app = get_visible_application(session, user, application_id)
    _ensure_can_score(session, user, app)
    valid = {c.id for c in criteria_of(session, app.job_posting_id)}
    ids = [s.criterion_id for s in data.scores]
    if len(ids) != len(set(ids)):
        raise BusinessRuleViolation("Un même critère apparaît plusieurs fois dans la requête")
    unknown = [str(i) for i in ids if i not in valid]
    if unknown:
        raise BusinessRuleViolation("Le critère doit appartenir à l'offre de la candidature",
                                    code="CRITERION_NOT_IN_POSTING", details={"criterion_ids": unknown})
    already = session.exec(select(CriterionScore.criterion_id).where(
        CriterionScore.application_id == app.id, CriterionScore.author_id == user.id,
        CriterionScore.criterion_id.in_(ids))).all()
    if already:
        raise Conflict("Vous avez déjà noté ce ou ces critères (utilisez PATCH pour corriger)",
                       code="DUPLICATE_SCORE", details={"criterion_ids": [str(i) for i in already]})
    created = [CriterionScore(application_id=app.id, criterion_id=s.criterion_id, author_id=user.id,
                              score=s.score, comment=s.comment) for s in data.scores]
    session.add_all(created)
    record(session, user, "criterion_scores.created", "application", app.id,
           {"scores": [{"criterion_id": s.criterion_id, "score": s.score} for s in data.scores]})
    session.commit()
    for c in created:
        session.refresh(c)
    return created


def update_score(session: Session, user: User, score_id: uuid.UUID, data: CriterionScoreUpdate) -> CriterionScore:
    score = get_or_404(session, CriterionScore, score_id, "Score")
    if score.author_id != user.id:
        raise NotFound("Score introuvable")
    app = session.get(Application, score.application_id)
    _ensure_can_score(session, user, app)
    changes = data.model_dump(exclude_unset=True)
    old = score.score
    for key, value in changes.items():
        setattr(score, key, value)
    session.add(score)
    record(session, user, "criterion_score.updated", "application", app.id,
           {"criterion_id": score.criterion_id, "old_score": old, **changes})
    session.commit()
    session.refresh(score)
    return score


def list_scores(session: Session, user: User, application_id: uuid.UUID) -> list[CriterionScore]:
    app = get_visible_application(session, user, application_id)
    if user.role == Role.CANDIDATE:
        raise Forbidden("Les scores ne sont pas accessibles aux candidats")
    stmt = select(CriterionScore).where(CriterionScore.application_id == app.id)
    if user.role not in FULL_READERS:
        stmt = stmt.where(CriterionScore.author_id == user.id)
    return list(session.exec(stmt.order_by(CriterionScore.created_at)))


# ---------------------------------------------------------------- synthèse
def build_synthesis(session: Session, user: User, application_id: uuid.UUID) -> Synthesis:
    if user.role not in SYNTHESIS_READERS:
        raise Forbidden("Synthèse réservée à la DRH, au recruteur et au manager demandeur")
    app = get_visible_application(session, user, application_id)
    _, req = application_context(session, app)
    criteria = [syn.CriterionInfo(c.id, c.value, c.is_mandatory, c.weight, c.min_score)
                for c in criteria_of(session, app.job_posting_id)]
    rows = session.exec(
        select(CriterionScore, User).join(User, User.id == CriterionScore.author_id)
        .where(CriterionScore.application_id == app.id)
    ).all()
    scores = [syn.ScoreInfo(s.criterion_id, s.author_id, f"{u.first_name} {u.last_name}", s.score, s.comment)
              for s, u in rows]
    result = syn.build(criteria, scores, req.manager_id)
    evals = session.exec(
        select(Evaluation, User).join(User, User.id == Evaluation.evaluator_id)
        .join(Interview, Interview.id == Evaluation.interview_id)
        .where(Interview.application_id == app.id, Evaluation.submitted_at.is_not(None))
    ).all()
    latest = session.exec(
        select(ApplicationMatchAssessment.score).where(ApplicationMatchAssessment.application_id == app.id)
        .order_by(ApplicationMatchAssessment.created_at.desc())
    ).first()
    return Synthesis(
        application_id=app.id,
        evaluator_weighted_score=result["evaluator_weighted_score"],
        manager_weighted_score=result["manager_weighted_score"],
        criteria=[asdict(r) for r in result["criteria"]],
        flagged_criteria=[asdict(r) for r in result["flagged_criteria"]],
        evaluations=[EvaluationSummary(evaluator_id=e.evaluator_id, evaluator_name=f"{u.first_name} {u.last_name}",
                                       overall_score=e.overall_score, recommendation=e.recommendation,
                                       comments=e.comments, submitted_at=e.submitted_at) for e, u in evals],
        latest_match_score=latest,
    )
