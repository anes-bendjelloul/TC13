import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.access import get_visible_application
from app.core.deps import CurrentUser, SessionDep, require_roles
from app.core.enums import ApplicationStatus, Role
from app.core.errors import error_responses
from app.core.pagination import Page, PageDep, page_response
from app.db.models import User
from app.modules.applications import service
from app.modules.applications.schemas import (
    ApplicationCreate,
    ApplicationDetail,
    ApplicationListItem,
    CVUpdate,
    ForwardToHR,
    ReasonInput,
    ScreeningDecision,
)

router = APIRouter(prefix="/applications", tags=["applications"])

RecruiterOnly = Annotated[User, Depends(require_roles(Role.RECRUITER))]
HROrManager = Annotated[User, Depends(require_roles(Role.HR, Role.MANAGER))]
E = error_responses


@router.post("", response_model=ApplicationDetail, status_code=status.HTTP_201_CREATED,
             summary="Enregistrer une candidature sur une offre publiée (recruteur)",
             description="Unique par (candidat, offre). Le CV doit appartenir au candidat.",
             responses=E(401, 403, 404, 409, 422))
def create_application(data: ApplicationCreate, session: SessionDep, recruiter: RecruiterOnly):
    return service.to_detail(session, service.create_application(session, recruiter, data))


@router.get("", response_model=Page[ApplicationListItem], summary="Lister les candidatures visibles",
            description="Le périmètre dépend du rôle. Par exemple, un candidat ne voit que ses candidatures "
            "et un évaluateur opérationnel que celles de ses entretiens en cours.",
            responses=E(401, 422))
def list_applications(session: SessionDep, user: CurrentUser, params: PageDep,
                      job_posting_id: uuid.UUID | None = None, status: ApplicationStatus | None = None,
                      candidate_id: uuid.UUID | None = None):
    items, total = service.list_applications(session, user, params, job_posting_id, status, candidate_id)
    return page_response(items, total, params)


@router.get("/{application_id}", response_model=ApplicationDetail, summary="Consulter une candidature",
            responses=E(401, 404, 422))
def get_application(application_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    return service.to_detail(session, get_visible_application(session, user, application_id))


@router.patch("/{application_id}/cv", response_model=ApplicationDetail, summary="Sélectionner le CV (recruteur)",
              responses=E(401, 403, 404, 409, 422))
def update_cv(application_id: uuid.UUID, data: CVUpdate, session: SessionDep, recruiter: RecruiterOnly):
    return service.to_detail(session, service.update_cv(session, recruiter, application_id, data.cv_id))


@router.post("/{application_id}/screen", response_model=ApplicationDetail,
             summary="Présélectionner ou écarter, avec motif (recruteur)", responses=E(401, 403, 404, 409, 422))
def screen(application_id: uuid.UUID, data: ScreeningDecision, session: SessionDep, recruiter: RecruiterOnly):
    return service.to_detail(session, service.screen(session, recruiter, application_id, data))


@router.post("/{application_id}/forward-to-hr", response_model=ApplicationDetail,
             summary="Transmettre la candidature évaluée à la DRH (recruteur)", responses=E(401, 403, 404, 409, 422))
def forward_to_hr(application_id: uuid.UUID, data: ForwardToHR, session: SessionDep, recruiter: RecruiterOnly):
    return service.to_detail(session, service.forward_to_hr(session, recruiter, application_id, data.summary))


@router.post("/{application_id}/request-complement", response_model=ApplicationDetail,
             summary="Demander une évaluation complémentaire (DRH, manager demandeur)",
             responses=E(401, 403, 404, 409, 422))
def request_complement(application_id: uuid.UUID, data: ReasonInput, session: SessionDep, user: HROrManager):
    return service.to_detail(session, service.request_complement(session, user, application_id, data.reason))


@router.post("/{application_id}/withdraw", response_model=ApplicationDetail,
             summary="Enregistrer le retrait du candidat (recruteur)", responses=E(401, 403, 404, 409, 422))
def withdraw(application_id: uuid.UUID, data: ReasonInput, session: SessionDep, recruiter: RecruiterOnly):
    return service.to_detail(session, service.withdraw(session, recruiter, application_id, data.reason))
