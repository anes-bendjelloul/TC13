import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.access import get_or_404
from app.core.deps import CurrentUser, SessionDep, require_roles
from app.core.enums import EmploymentStatus, Role
from app.core.errors import error_responses
from app.core.pagination import Page, PageDep, page_response
from app.db.models import Employee, User
from app.modules.employees import service
from app.modules.employees.schemas import EmployeeRead, EmployeeUpdate

router = APIRouter(prefix="/employees", tags=["employees"])

HROnly = Annotated[User, Depends(require_roles(Role.HR))]
E = error_responses


@router.get("", response_model=Page[EmployeeRead], summary="Lister les employés recrutés (DRH)",
            responses=E(401, 403, 422))
def list_employees(session: SessionDep, _: HROnly, params: PageDep,
                   employment_status: EmploymentStatus | None = None,
                   search: Annotated[str | None, Query(max_length=100)] = None):
    items, total = service.list_employees(session, params, employment_status, search)
    return page_response(items, total, params)


@router.get("/me", response_model=EmployeeRead, summary="Mon profil employé", responses=E(401, 404))
def my_profile(session: SessionDep, user: CurrentUser):
    return service.my_profile(session, user)


@router.get("/{employee_id}", response_model=EmployeeRead, summary="Consulter un employé (DRH)",
            responses=E(401, 403, 404, 422))
def get_employee(employee_id: uuid.UUID, session: SessionDep, _: HROnly):
    return get_or_404(session, Employee, employee_id, "Employé")


@router.patch("/{employee_id}", response_model=EmployeeRead,
              summary="Compléter ou modifier un profil employé (DRH)", responses=E(401, 403, 404, 422))
def update_employee(employee_id: uuid.UUID, data: EmployeeUpdate, session: SessionDep, hr: HROnly):
    return service.update_employee(session, hr, employee_id, data)
