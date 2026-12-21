import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.access import get_or_404
from app.core.deps import SessionDep, require_roles
from app.core.enums import STAFF_ROLES, Role
from app.core.errors import error_responses
from app.core.pagination import Page, PageDep, page_response
from app.db.models import Structure, User
from app.modules.structures import service
from app.modules.structures.schemas import StructureCreate, StructureRead, StructureUpdate

router = APIRouter(prefix="/structures", tags=["structures"])

HROnly = Annotated[User, Depends(require_roles(Role.HR))]
Staff = Annotated[User, Depends(require_roles(*STAFF_ROLES))]


@router.post("", response_model=StructureRead, status_code=status.HTTP_201_CREATED, summary="Créer une structure (DRH)",
             responses=error_responses(401, 403, 422))
def create_structure(data: StructureCreate, session: SessionDep, actor: HROnly):
    return service.create_structure(session, actor, data)


@router.get("", response_model=Page[StructureRead], summary="Lister les structures (personnel interne)",
            responses=error_responses(401, 403, 422))
def list_structures(
    session: SessionDep,
    _: Staff,
    params: PageDep,
    parent_id: uuid.UUID | None = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
):
    items, total = service.list_structures(session, params, parent_id, search)
    return page_response(items, total, params)


@router.get("/{structure_id}", response_model=StructureRead, summary="Consulter une structure",
            responses=error_responses(401, 403, 404, 422))
def get_structure(structure_id: uuid.UUID, session: SessionDep, _: Staff):
    return get_or_404(session, Structure, structure_id, "Structure")


@router.patch("/{structure_id}", response_model=StructureRead, summary="Modifier une structure (DRH)",
              responses=error_responses(401, 403, 404, 422))
def update_structure(structure_id: uuid.UUID, data: StructureUpdate, session: SessionDep, actor: HROnly):
    return service.update_structure(session, actor, structure_id, data)
