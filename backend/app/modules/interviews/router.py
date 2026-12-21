import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.deps import CurrentUser, SessionDep, require_roles
from app.core.enums import InterviewStatus, Role
from app.core.errors import error_responses
from app.core.pagination import Page, PageDep, page_response
from app.db.models import User
from app.modules.interviews import service
from app.modules.interviews.schemas import (
    CancelInput,
    EvaluatorAssign,
    InterviewCreate,
    InterviewDetail,
    InterviewRead,
    InterviewUpdate,
    RescheduleRequest,
)

router = APIRouter(prefix="/interviews", tags=["interviews"])

Coordinator = Annotated[User, Depends(require_roles(Role.INTERNAL_EVALUATOR))]
CandidateOnly = Annotated[User, Depends(require_roles(Role.CANDIDATE))]
Confirmers = Annotated[User, Depends(require_roles(Role.CANDIDATE, Role.INTERNAL_EVALUATOR))]
Completers = Annotated[User, Depends(require_roles(Role.INTERNAL_EVALUATOR, Role.OPERATIONAL_EVALUATOR))]
E = error_responses


@router.post("", response_model=InterviewDetail, status_code=status.HTTP_201_CREATED,
             summary="Planifier un entretien et désigner les évaluateurs (évaluateur interne)",
             description="La candidature passe de SHORTLISTED à IN_EVALUATION.",
             responses=E(401, 403, 404, 409, 422))
def create_interview(data: InterviewCreate, session: SessionDep, coordinator: Coordinator):
    return service.to_detail(session, service.create_interview(session, coordinator, data))


@router.get("", response_model=Page[InterviewRead], summary="Lister les entretiens visibles (calendrier)",
            responses=E(401, 422))
def list_interviews(session: SessionDep, user: CurrentUser, params: PageDep,
                    application_id: uuid.UUID | None = None, status: InterviewStatus | None = None,
                    evaluator_id: uuid.UUID | None = None, date_from: datetime | None = None,
                    date_to: datetime | None = None):
    items, total = service.list_interviews(session, user, params, application_id, status, evaluator_id,
                                           date_from, date_to)
    return page_response(items, total, params)


@router.get("/{interview_id}", response_model=InterviewDetail, summary="Consulter un entretien",
            responses=E(401, 404, 422))
def get_interview(interview_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    return service.to_detail(session, service.get_visible_interview(session, user, interview_id))


@router.patch("/{interview_id}", response_model=InterviewDetail,
              summary="Modifier ou reprogrammer un entretien (évaluateur interne)",
              description="Une nouvelle date remet le statut à PROPOSED : le candidat doit reconfirmer.",
              responses=E(401, 403, 404, 409, 422))
def update_interview(interview_id: uuid.UUID, data: InterviewUpdate, session: SessionDep, coordinator: Coordinator):
    return service.to_detail(session, service.update_interview(session, coordinator, interview_id, data))


@router.post("/{interview_id}/evaluators", response_model=InterviewDetail, status_code=status.HTTP_201_CREATED,
             summary="Affecter un évaluateur (évaluateur interne)", responses=E(401, 403, 404, 409, 422))
def add_evaluator(interview_id: uuid.UUID, data: EvaluatorAssign, session: SessionDep, coordinator: Coordinator):
    return service.to_detail(session, service.add_evaluator(session, coordinator, interview_id, data.evaluator_id))


@router.delete("/{interview_id}/evaluators/{evaluator_id}", response_model=InterviewDetail,
               summary="Retirer un évaluateur, par exemple en cas de désistement (évaluateur interne)",
               responses=E(401, 403, 404, 409, 422))
def remove_evaluator(interview_id: uuid.UUID, evaluator_id: uuid.UUID, session: SessionDep,
                     coordinator: Coordinator):
    return service.to_detail(session, service.remove_evaluator(session, coordinator, interview_id, evaluator_id))


@router.post("/{interview_id}/confirm", response_model=InterviewDetail,
             summary="Confirmer le créneau (candidat, ou évaluateur interne pour lui)",
             responses=E(401, 403, 404, 409))
def confirm(interview_id: uuid.UUID, session: SessionDep, user: Confirmers):
    return service.to_detail(session, service.confirm(session, user, interview_id))


@router.post("/{interview_id}/request-reschedule", response_model=InterviewDetail,
             summary="Demander une autre date (candidat)", responses=E(401, 403, 404, 409, 422))
def request_reschedule(interview_id: uuid.UUID, data: RescheduleRequest, session: SessionDep, user: CandidateOnly):
    return service.to_detail(session, service.request_reschedule(session, user, interview_id, data.reason,
                                                                 data.preferred_dates))


@router.post("/{interview_id}/complete", response_model=InterviewDetail,
             summary="Marquer l'entretien comme réalisé (évaluateur interne ou évaluateur affecté)",
             responses=E(401, 403, 404, 409))
def complete(interview_id: uuid.UUID, session: SessionDep, user: Completers):
    return service.to_detail(session, service.complete(session, user, interview_id))


@router.post("/{interview_id}/cancel", response_model=InterviewDetail, summary="Annuler un entretien (évaluateur interne)",
             responses=E(401, 403, 404, 409, 422))
def cancel(interview_id: uuid.UUID, data: CancelInput, session: SessionDep, coordinator: Coordinator):
    return service.to_detail(session, service.cancel(session, coordinator, interview_id, data.reason))
