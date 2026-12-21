import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.access import get_visible_posting
from app.core.deps import CurrentUser, SessionDep, require_roles
from app.core.enums import JobPostingStatus, Role
from app.core.errors import error_responses
from app.core.pagination import Page, PageDep, page_response
from app.db.models import User
from app.modules.job_postings import service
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

router = APIRouter(prefix="/job-postings", tags=["job_postings"])

RecruiterOnly = Annotated[User, Depends(require_roles(Role.RECRUITER))]
HROnly = Annotated[User, Depends(require_roles(Role.HR))]
ManagerOnly = Annotated[User, Depends(require_roles(Role.MANAGER))]
RecruiterOrHR = Annotated[User, Depends(require_roles(Role.RECRUITER, Role.HR))]
E = error_responses


@router.post("", response_model=PostingDetail, status_code=status.HTTP_201_CREATED,
             summary="Créer une offre depuis une demande approuvée (recruteur)", responses=E(401, 403, 404, 409, 422))
def create_posting(data: PostingCreate, session: SessionDep, recruiter: RecruiterOnly):
    return service.to_detail(session, service.create_posting(session, recruiter, data))


@router.get("", response_model=Page[PostingRead], summary="Lister les offres visibles", responses=E(401, 422))
def list_postings(session: SessionDep, user: CurrentUser, params: PageDep, status: JobPostingStatus | None = None,
                  recruitment_request_id: uuid.UUID | None = None,
                  search: Annotated[str | None, Query(max_length=100)] = None):
    items, total = service.list_postings(session, user, params, status, recruitment_request_id, search)
    return page_response(items, total, params)


@router.get("/{posting_id}", response_model=PostingDetail, summary="Consulter une offre, ses critères et l'AHP",
            responses=E(401, 404, 422))
def get_posting(posting_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    return service.to_detail(session, get_visible_posting(session, user, posting_id))


@router.patch("/{posting_id}", response_model=PostingDetail, summary="Modifier une offre en brouillon (recruteur)",
              description="Chaque modification incrémente `version`.", responses=E(401, 403, 404, 409, 422))
def update_posting(posting_id: uuid.UUID, data: PostingUpdate, session: SessionDep, recruiter: RecruiterOnly):
    return service.to_detail(session, service.update_posting(session, recruiter, posting_id, data))


@router.post("/{posting_id}/submit", response_model=PostingDetail,
             summary="Soumettre l'offre et sa stratégie de diffusion à la DRH (recruteur)",
             responses=E(401, 403, 404, 409, 422))
def submit_posting(posting_id: uuid.UUID, session: SessionDep, recruiter: RecruiterOnly):
    return service.to_detail(session, service.submit_posting(session, recruiter, posting_id))


@router.post("/{posting_id}/review", response_model=PostingDetail,
             summary="Valider (publier) l'offre ou demander des modifications (DRH)",
             description="APPROVE exige que les poids AHP aient été validés.",
             responses=E(401, 403, 404, 409, 422))
def review_posting(posting_id: uuid.UUID, data: PostingReview, session: SessionDep, hr: HROnly):
    return service.to_detail(session, service.review_posting(session, hr, posting_id, data))


@router.post("/{posting_id}/close", response_model=PostingDetail, summary="Clôturer une offre publiée",
             responses=E(401, 403, 404, 409))
def close_posting(posting_id: uuid.UUID, session: SessionDep, user: RecruiterOrHR):
    return service.to_detail(session, service.close_posting(session, user, posting_id))


@router.post("/{posting_id}/cancel", response_model=PostingDetail, summary="Annuler une offre non publiée",
             responses=E(401, 403, 404, 409))
def cancel_posting(posting_id: uuid.UUID, session: SessionDep, user: RecruiterOrHR):
    return service.to_detail(session, service.cancel_posting(session, user, posting_id))


# ----------------------------------------------------------------- critères
@router.get("/{posting_id}/criteria", response_model=list[CriterionRead], summary="Lister les critères",
            responses=E(401, 404))
def list_criteria(posting_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    posting = get_visible_posting(session, user, posting_id)
    return service.criteria_of(session, posting.id)


@router.post("/{posting_id}/criteria", response_model=CriterionRead, status_code=status.HTTP_201_CREATED,
             summary="Ajouter un critère (recruteur)",
             description="Efface la matrice AHP et la validation des poids. Refusé après le premier score.",
             responses=E(401, 403, 404, 409, 422))
def add_criterion(posting_id: uuid.UUID, data: CriterionCreate, session: SessionDep, recruiter: RecruiterOnly):
    return service.add_criterion(session, recruiter, posting_id, data)


@router.post("/{posting_id}/criteria/from-skills", response_model=list[CriterionRead],
             summary="Générer les critères à partir des compétences de la demande (recruteur)",
             description="MUST_HAVE devient un critère obligatoire ; la famille devient la catégorie du critère.",
             responses=E(401, 403, 404, 409))
def criteria_from_skills(posting_id: uuid.UUID, session: SessionDep, recruiter: RecruiterOnly):
    return service.criteria_from_skills(session, recruiter, posting_id)


@router.patch("/{posting_id}/criteria/{criterion_id}", response_model=CriterionRead,
              summary="Modifier un critère (recruteur)", responses=E(401, 403, 404, 409, 422))
def update_criterion(posting_id: uuid.UUID, criterion_id: uuid.UUID, data: CriterionUpdate, session: SessionDep,
                     recruiter: RecruiterOnly):
    return service.update_criterion(session, recruiter, posting_id, criterion_id, data)


@router.delete("/{posting_id}/criteria/{criterion_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Supprimer un critère (recruteur)", responses=E(401, 403, 404, 409))
def delete_criterion(posting_id: uuid.UUID, criterion_id: uuid.UUID, session: SessionDep, recruiter: RecruiterOnly):
    service.delete_criterion(session, recruiter, posting_id, criterion_id)


# ---------------------------------------------------------------------- AHP
@router.get("/{posting_id}/ahp", response_model=AHPRead, summary="Consulter la matrice AHP, les poids et le CR",
            responses=E(401, 404))
def get_ahp(posting_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    return service.ahp_read(session, get_visible_posting(session, user, posting_id))


@router.put("/{posting_id}/ahp", response_model=AHPRead,
            summary="Saisir les comparaisons par paires (manager demandeur)",
            description="Le système calcule les poids (vecteur propre) et le ratio de cohérence (CR). "
            "Les poids sont écrits dans job_criteria.weight et la validation DRH est remise à zéro.",
            responses=E(401, 403, 404, 409, 422))
def set_ahp(posting_id: uuid.UUID, data: AHPInput, session: SessionDep, manager: ManagerOnly):
    return service.set_ahp(session, manager, posting_id, data)


@router.post("/{posting_id}/ahp/validate", response_model=AHPRead,
             summary="Valider les poids (DRH, seulement si CR ≤ 0,10)", responses=E(401, 403, 404, 409, 422))
def validate_weights(posting_id: uuid.UUID, session: SessionDep, hr: HROnly):
    return service.validate_weights(session, hr, posting_id)
