import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.deps import CurrentUser, SessionDep, require_roles
from app.core.enums import Role
from app.core.errors import error_responses
from app.db.models import User
from app.modules.evaluations import service
from app.modules.evaluations.schemas import (
    CriterionScoreBatch,
    CriterionScoreRead,
    CriterionScoreUpdate,
    EvaluationCreate,
    EvaluationRead,
    EvaluationUpdate,
    Synthesis,
)

router = APIRouter(tags=["evaluations"])

EvaluatorOnly = Annotated[User, Depends(require_roles(Role.OPERATIONAL_EVALUATOR))]
Scorers = Annotated[User, Depends(require_roles(Role.OPERATIONAL_EVALUATOR, Role.MANAGER))]
E = error_responses


@router.post("/interviews/{interview_id}/evaluations", response_model=EvaluationRead,
             status_code=status.HTTP_201_CREATED,
             summary="Rédiger son rapport d'évaluation (évaluateur affecté)",
             description="Entretien COMPLETED requis. Une seule évaluation par évaluateur et par entretien. "
             "Avec `submit=true`, le rapport est soumis immédiatement.",
             responses=E(401, 403, 404, 409, 422))
def create_evaluation(interview_id: uuid.UUID, data: EvaluationCreate, session: SessionDep, user: EvaluatorOnly):
    return service.create_evaluation(session, user, interview_id, data)


@router.get("/interviews/{interview_id}/evaluations", response_model=list[EvaluationRead],
            summary="Évaluations d'un entretien", description="Un évaluateur opérationnel ne voit que la sienne.",
            responses=E(401, 403, 404, 422))
def list_evaluations(interview_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    return service.list_for_interview(session, user, interview_id)


@router.get("/evaluations/{evaluation_id}", response_model=EvaluationRead, summary="Consulter une évaluation",
            responses=E(401, 404, 422))
def get_evaluation(evaluation_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    return service.get_visible_evaluation(session, user, evaluation_id)


@router.patch("/evaluations/{evaluation_id}", response_model=EvaluationRead,
              summary="Modifier son brouillon d'évaluation", responses=E(401, 403, 404, 409, 422))
def update_evaluation(evaluation_id: uuid.UUID, data: EvaluationUpdate, session: SessionDep, user: EvaluatorOnly):
    return service.update_evaluation(session, user, evaluation_id, data)


@router.post("/evaluations/{evaluation_id}/submit", response_model=EvaluationRead,
             summary="Soumettre son évaluation (définitif)", responses=E(401, 403, 404, 409, 422))
def submit_evaluation(evaluation_id: uuid.UUID, session: SessionDep, user: EvaluatorOnly):
    return service.submit_evaluation(session, user, evaluation_id)


@router.post("/applications/{application_id}/criterion-scores", response_model=list[CriterionScoreRead],
             status_code=status.HTTP_201_CREATED,
             summary="Noter des critères de 1 à 5 (évaluateur affecté ou manager demandeur)",
             description="Le premier score verrouille les critères, les poids et les seuils de l'offre. "
             "Unique par (candidature, critère, auteur).",
             responses=E(401, 403, 404, 409, 422))
def add_scores(application_id: uuid.UUID, data: CriterionScoreBatch, session: SessionDep, user: Scorers):
    return service.add_scores(session, user, application_id, data)


@router.get("/applications/{application_id}/criterion-scores", response_model=list[CriterionScoreRead],
            summary="Scores par critère d'une candidature", responses=E(401, 403, 404, 422))
def list_scores(application_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    return service.list_scores(session, user, application_id)


@router.patch("/criterion-scores/{score_id}", response_model=CriterionScoreRead,
              summary="Corriger son score (avant la décision finale)", responses=E(401, 403, 404, 409, 422))
def update_score(score_id: uuid.UUID, data: CriterionScoreUpdate, session: SessionDep, user: Scorers):
    return service.update_score(session, user, score_id, data)


@router.get("/applications/{application_id}/synthesis", response_model=Synthesis,
            summary="Synthèse : scores pondérés évaluateurs et manager, points de désaccord",
            description="Aide la DRH à comparer les avis (CDC p.8). Les critères à vérifier sont triés : "
            "obligatoires d'abord, puis par poids.",
            responses=E(401, 403, 404, 422))
def synthesis(application_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    return service.build_synthesis(session, user, application_id)
