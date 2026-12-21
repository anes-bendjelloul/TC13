import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.access import get_visible_request
from app.core.deps import CurrentUser, SessionDep, require_roles
from app.core.enums import RequestStatus, Role
from app.core.errors import error_responses
from app.core.pagination import Page, PageDep, page_response
from app.db.models import User
from app.modules.recruitment_requests import service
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

router = APIRouter(prefix="/recruitment-requests", tags=["recruitment_requests"])

ManagerOnly = Annotated[User, Depends(require_roles(Role.MANAGER))]
HROnly = Annotated[User, Depends(require_roles(Role.HR))]
E = error_responses


@router.post("", response_model=RequestDetail, status_code=status.HTTP_201_CREATED,
             summary="Créer une demande de recrutement avec ses compétences (manager)",
             description="La demande est créée au statut DRAFT. Elle doit être soumise pour être examinée par la DRH.",
             responses=E(401, 403, 422))
def create_request(data: RequestCreate, session: SessionDep, manager: ManagerOnly):
    return service.to_detail(session, service.create_request(session, manager, data))


@router.get("", response_model=Page[RequestRead], summary="Lister les demandes visibles",
            description="Manager : ses demandes. DRH : toutes sauf les brouillons. Recruteur : demandes approuvées.",
            responses=E(401, 422))
def list_requests(session: SessionDep, user: CurrentUser, params: PageDep,
                  status: RequestStatus | None = None, structure_id: uuid.UUID | None = None):
    items, total = service.list_requests(session, user, params, status, structure_id)
    return page_response(items, total, params)


@router.get("/{request_id}", response_model=RequestDetail, summary="Consulter une demande et ses compétences",
            responses=E(401, 404, 422))
def get_request(request_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    return service.to_detail(session, get_visible_request(session, user, request_id))


@router.patch("/{request_id}", response_model=RequestDetail, summary="Modifier sa demande (DRAFT ou NEEDS_CLARIFICATION)",
              responses=E(401, 403, 404, 409, 422))
def update_request(request_id: uuid.UUID, data: RequestUpdate, session: SessionDep, manager: ManagerOnly):
    return service.to_detail(session, service.update_request(session, manager, request_id, data))


@router.post("/{request_id}/submit", response_model=RequestDetail, summary="Soumettre la demande à la DRH",
             responses=E(401, 403, 404, 409, 422))
def submit_request(request_id: uuid.UUID, session: SessionDep, manager: ManagerOnly):
    return service.to_detail(session, service.submit_request(session, manager, request_id))


@router.post("/{request_id}/cancel", response_model=RequestDetail, summary="Annuler sa demande",
             responses=E(401, 403, 404, 409))
def cancel_request(request_id: uuid.UUID, session: SessionDep, manager: ManagerOnly):
    return service.to_detail(session, service.cancel_request(session, manager, request_id))


@router.post("/{request_id}/review", response_model=RequestDetail,
             summary="Examiner une demande : approuver, refuser ou demander des précisions (DRH)",
             description="Le commentaire est obligatoire pour REJECT et REQUEST_CLARIFICATION.",
             responses=E(401, 403, 404, 409, 422))
def review_request(request_id: uuid.UUID, data: ReviewAction, session: SessionDep, hr: HROnly):
    return service.to_detail(session, service.review_request(session, hr, request_id, data))


@router.get("/{request_id}/skills", response_model=list[SkillRead], summary="Lister les compétences d'une demande",
            responses=E(401, 404))
def list_skills(request_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    req = get_visible_request(session, user, request_id)
    return service.skills_of(session, req.id)


@router.post("/{request_id}/skills", response_model=SkillRead, status_code=status.HTTP_201_CREATED,
             summary="Ajouter une compétence (manager auteur)", responses=E(401, 403, 404, 409, 422))
def add_skill(request_id: uuid.UUID, data: SkillCreate, session: SessionDep, manager: ManagerOnly):
    return service.add_skill(session, manager, request_id, data)


@router.patch("/{request_id}/skills/{skill_id}", response_model=SkillRead, summary="Modifier une compétence",
              responses=E(401, 403, 404, 409, 422))
def update_skill(request_id: uuid.UUID, skill_id: uuid.UUID, data: SkillUpdate, session: SessionDep,
                 manager: ManagerOnly):
    return service.update_skill(session, manager, request_id, skill_id, data)


@router.delete("/{request_id}/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Supprimer une compétence", responses=E(401, 403, 404, 409))
def delete_skill(request_id: uuid.UUID, skill_id: uuid.UUID, session: SessionDep, manager: ManagerOnly):
    service.delete_skill(session, manager, request_id, skill_id)
