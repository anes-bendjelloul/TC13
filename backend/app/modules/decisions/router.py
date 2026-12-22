import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.deps import CurrentUser, SessionDep, require_roles
from app.core.enums import Role
from app.core.errors import error_responses
from app.core.pagination import Page, PageDep, page_response
from app.db.models import User
from app.modules.decisions import service
from app.modules.decisions.schemas import DecisionCreate, DecisionDetail, DecisionRead, NoHireDecision

router = APIRouter(tags=["decisions"])

HROnly = Annotated[User, Depends(require_roles(Role.HR))]
ManagerOnly = Annotated[User, Depends(require_roles(Role.MANAGER))]
E = error_responses


@router.post("/applications/{application_id}/decisions", response_model=DecisionDetail,
             status_code=status.HTTP_201_CREATED,
             summary="Enregistrer une décision HIRE ou REJECT (DRH)",
             description="La candidature doit être EVALUATED. La décision reste en attente jusqu'à "
             "l'approbation du manager demandeur.", responses=E(401, 403, 404, 409, 422))
def record_decision(application_id: uuid.UUID, data: DecisionCreate, session: SessionDep, hr: HROnly):
    return service.to_detail(session, service.record_decision(session, hr, application_id, data))


@router.post("/job-postings/{posting_id}/no-hire-decisions", response_model=list[DecisionDetail],
             status_code=status.HTTP_201_CREATED,
             summary="Décider de ne retenir personne sur une offre (DRH)",
             description="Crée une décision NO_HIRE sur chaque candidature EVALUATED de l'offre. Chacune doit "
             "ensuite être approuvée par le manager.", responses=E(401, 403, 404, 409, 422))
def record_no_hire(posting_id: uuid.UUID, data: NoHireDecision, session: SessionDep, hr: HROnly):
    return [service.to_detail(session, d) for d in service.record_no_hire(session, hr, posting_id, data.reason)]


@router.post("/decisions/{decision_id}/approve", response_model=DecisionDetail,
             summary="Approuver la décision (manager demandeur) : elle devient finale",
             description="HIRE : la candidature passe HIRED et le profil employé est créé. Sinon : NOT_SELECTED.",
             responses=E(401, 403, 404, 409, 422))
def approve(decision_id: uuid.UUID, session: SessionDep, manager: ManagerOnly):
    decision, employee_id = service.approve(session, manager, decision_id)
    return service.to_detail(session, decision, employee_id)


@router.get("/decisions", response_model=Page[DecisionRead], summary="Lister les décisions (DRH, manager, recruteur)",
            description="`pending_manager_approval=true` : décisions en attente de l'approbation du manager.",
            responses=E(401, 403, 422))
def list_decisions(session: SessionDep, user: CurrentUser, params: PageDep,
                   pending_manager_approval: bool | None = None, job_posting_id: uuid.UUID | None = None):
    items, total = service.list_decisions(session, user, params, pending_manager_approval, job_posting_id)
    return page_response(items, total, params)


@router.get("/decisions/{decision_id}", response_model=DecisionDetail, summary="Consulter une décision",
            responses=E(401, 404, 422))
def get_decision(decision_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    return service.to_detail(session, service.get_visible_decision(session, user, decision_id))


@router.get("/applications/{application_id}/decisions", response_model=list[DecisionDetail],
            summary="Historique des décisions d'une candidature", responses=E(401, 403, 404, 422))
def history(application_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    return [service.to_detail(session, d) for d in service.history(session, user, application_id)]
