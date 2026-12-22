import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.deps import CurrentUser, SessionDep, require_roles
from app.core.enums import Role
from app.core.errors import error_responses
from app.db.models import User
from app.modules.matching import service
from app.modules.matching.schemas import MatchAssessmentCreate, MatchAssessmentRead, Ranking

router = APIRouter(tags=["matching"])

RecruiterOnly = Annotated[User, Depends(require_roles(Role.RECRUITER))]
E = error_responses


@router.post("/applications/{application_id}/match-assessments", response_model=MatchAssessmentRead,
             status_code=status.HTTP_201_CREATED,
             summary="Enregistrer un résultat de matching IA (recruteur ou assistant IA avec son jeton)",
             description="Crée toujours une nouvelle ligne (historique). Sans criteria_snapshot, le backend "
             "fige les critères actuels de l'offre. Le score n'a aucun effet sur le workflow.",
             responses=E(401, 403, 404, 409, 422))
def create_assessment(application_id: uuid.UUID, data: MatchAssessmentCreate, session: SessionDep,
                      recruiter: RecruiterOnly):
    return service.create_assessment(session, recruiter, application_id, data)


@router.get("/applications/{application_id}/match-assessments", response_model=list[MatchAssessmentRead],
            summary="Historique des scores de matching (DRH, recruteur, manager demandeur)",
            responses=E(401, 403, 404, 422))
def history(application_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    return service.history(session, user, application_id)


@router.get("/job-postings/{posting_id}/match-ranking", response_model=Ranking,
            summary="Classement indicatif des candidatures par dernier score IA",
            responses=E(401, 403, 404, 422))
def ranking(posting_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    return service.ranking(session, user, posting_id)
