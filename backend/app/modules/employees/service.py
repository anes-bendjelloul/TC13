"""Profils employés. Ils sont créés uniquement par la finalisation d'une décision HIRE
(module decisions) : pas de création manuelle, la traçabilité est garantie."""

import uuid

from sqlalchemy import or_
from sqlmodel import Session, select

from app.core.access import OWN_FILE_ROLES, get_or_404, owns_candidate
from app.core.enums import EmploymentStatus
from app.core.errors import NotFound
from app.core.pagination import PageParams, paginate
from app.db.models import Candidate, Employee, User
from app.modules.audit.service import record
from app.modules.employees.schemas import EmployeeUpdate


def list_employees(session: Session, params: PageParams, employment_status: EmploymentStatus | None,
                   search: str | None):
    stmt = select(Employee)
    if employment_status:
        stmt = stmt.where(Employee.employment_status == employment_status)
    if search:
        like = f"%{search}%"
        stmt = stmt.join(Candidate, Candidate.id == Employee.candidate_id).where(
            or_(Employee.employee_number.ilike(like), Employee.job_title.ilike(like),
                Candidate.first_name.ilike(like), Candidate.last_name.ilike(like)))
    return paginate(session, stmt, params, order_by=Employee.created_at.desc())


def my_profile(session: Session, user: User) -> Employee:
    if user.role not in OWN_FILE_ROLES:  # rattachement par email : réservé aux comptes CANDIDATE/EMPLOYEE
        raise NotFound("Aucun profil employé pour ce compte")
    stmt = (select(Employee).join(Candidate, Candidate.id == Employee.candidate_id)
            .where(owns_candidate(user)).order_by(Employee.created_at.desc()))
    emp = session.exec(stmt).first()
    if emp is None:
        raise NotFound("Aucun profil employé pour ce compte")
    return emp


def update_employee(session: Session, hr: User, employee_id: uuid.UUID, data: EmployeeUpdate) -> Employee:
    emp = get_or_404(session, Employee, employee_id, "Employé")
    changes = data.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(emp, key, value)
    session.add(emp)
    record(session, hr, "employee.updated", "employee", emp.id, changes)
    session.commit()
    session.refresh(emp)
    return emp
