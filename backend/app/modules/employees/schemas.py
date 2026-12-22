import uuid
from datetime import date, datetime

from app.core.enums import EmploymentStatus
from app.core.schemas import InputModel, ORMRead, ShortStr


class EmployeeUpdate(InputModel):
    department: ShortStr | None = None
    job_title: ShortStr | None = None
    hire_date: date | None = None
    employment_status: EmploymentStatus | None = None


class EmployeeRead(ORMRead):
    id: uuid.UUID
    candidate_id: uuid.UUID
    application_id: uuid.UUID | None
    employee_number: str
    department: str | None
    job_title: str | None
    hire_date: date | None
    employment_status: EmploymentStatus
    created_at: datetime
    updated_at: datetime
