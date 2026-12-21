import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.access import candidate_of_user, get_or_404
from app.core.deps import SessionDep, require_roles
from app.core.enums import Role
from app.core.errors import NotFound, error_responses
from app.core.pagination import Page, PageDep, page_response
from app.db.models import Candidate, User
from app.modules.candidates import service
from app.modules.candidates.schemas import (
    CandidateAccountCreate,
    CandidateAccountRead,
    CandidateCreate,
    CandidateRead,
    CandidateUpdate,
)

router = APIRouter(prefix="/candidates", tags=["candidates"])

RecruiterOrHR = Annotated[User, Depends(require_roles(Role.RECRUITER, Role.HR))]
HROnly = Annotated[User, Depends(require_roles(Role.HR))]
CandidateOnly = Annotated[User, Depends(require_roles(Role.CANDIDATE))]
E = error_responses


@router.post("", response_model=CandidateRead, status_code=status.HTTP_201_CREATED,
             summary="Enregistrer un candidat (recruteur, DRH)", responses=E(401, 403, 422))
def create_candidate(data: CandidateCreate, session: SessionDep, actor: RecruiterOrHR):
    return service.create_candidate(session, actor, data)


@router.get("", response_model=Page[CandidateRead], summary="Rechercher des candidats (recruteur, DRH)",
            responses=E(401, 403, 422))
def list_candidates(session: SessionDep, _: RecruiterOrHR, params: PageDep,
                    search: Annotated[str | None, Query(max_length=100)] = None):
    items, total = service.list_candidates(session, params, search)
    return page_response(items, total, params)


@router.get("/me", response_model=CandidateRead, summary="Mon profil candidat (candidat)", responses=E(401, 403, 404))
def my_profile(session: SessionDep, user: CandidateOnly):
    candidate = candidate_of_user(session, user)
    if candidate is None:
        raise NotFound("Aucun profil candidat lié à ce compte")
    return candidate


@router.get("/{candidate_id}", response_model=CandidateRead, summary="Consulter un candidat (recruteur, DRH)",
            responses=E(401, 403, 404, 422))
def get_candidate(candidate_id: uuid.UUID, session: SessionDep, _: RecruiterOrHR):
    return get_or_404(session, Candidate, candidate_id, "Candidat")


@router.patch("/{candidate_id}", response_model=CandidateRead, summary="Modifier un candidat (recruteur, DRH)",
              responses=E(401, 403, 404, 409, 422))
def update_candidate(candidate_id: uuid.UUID, data: CandidateUpdate, session: SessionDep, actor: RecruiterOrHR):
    return service.update_candidate(session, actor, candidate_id, data)


@router.post("/{candidate_id}/account", response_model=CandidateAccountRead, status_code=status.HTTP_201_CREATED,
             summary="Créer le compte de connexion du candidat (DRH)",
             description="Crée un utilisateur CANDIDATE avec l'email du candidat. Le compte est rattaché à la fiche "
                         "par l'email : celui-ci ne peut plus être modifié ensuite.",
             responses=E(401, 403, 404, 409, 422))
def create_account(candidate_id: uuid.UUID, data: CandidateAccountCreate, session: SessionDep, hr: HROnly):
    candidate, user = service.create_account(session, hr, candidate_id, data.password)
    return CandidateAccountRead(**CandidateRead.model_validate(candidate).model_dump(), user_id=user.id)
