import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.deps import SessionDep, require_roles
from app.core.enums import Role
from app.core.errors import error_responses
from app.core.pagination import Page, PageDep, page_response
from app.db.models import User
from app.modules.audit import service
from app.modules.audit.schemas import AuditLogRead

router = APIRouter(prefix="/audit-logs", tags=["audit"])

HROnly = Annotated[User, Depends(require_roles(Role.HR))]


@router.get(
    "",
    response_model=Page[AuditLogRead],
    summary="Consulter le journal d'audit (DRH)",
    description="Permet de reconstituer le déroulement d'un recrutement (annexe, entretien 3). "
    "Filtrer par entité, par exemple entity_type=application et entity_id=<uuid>.",
    responses=error_responses(401, 403, 422),
)
def list_audit_logs(
    session: SessionDep,
    _: HROnly,
    params: PageDep,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    action: Annotated[str | None, Query(max_length=100)] = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
):
    items, total = service.list_logs(session, params, entity_type, entity_id, user_id, action, date_from, date_to)
    return page_response(items, total, params)
