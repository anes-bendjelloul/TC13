import uuid
from datetime import UTC, datetime

from pydantic import Field, field_validator

from app.core.enums import InterviewStatus
from app.core.schemas import InputModel, LongText, ORMRead, Reason, ShortStr
from app.modules.users.schemas import UserBrief


def _future(v: datetime | None) -> datetime | None:
    if v is None:
        return v
    if v.tzinfo is None:
        raise ValueError("La date doit préciser son fuseau horaire (ex. 2027-01-15T10:00:00+01:00)")
    if v <= datetime.now(UTC):
        raise ValueError("La date de l'entretien doit être dans le futur")
    return v


class InterviewCreate(InputModel):
    application_id: uuid.UUID
    scheduled_at: datetime
    location: ShortStr | None = None
    notes: LongText | None = Field(default=None, description="Type d'entretien, déroulé, consignes au candidat")
    evaluator_ids: list[uuid.UUID] = Field(min_length=1, max_length=10)

    _check_date = field_validator("scheduled_at")(_future)


class InterviewUpdate(InputModel):
    scheduled_at: datetime | None = None
    location: ShortStr | None = None
    notes: LongText | None = None

    _check_date = field_validator("scheduled_at")(_future)


class EvaluatorAssign(InputModel):
    evaluator_id: uuid.UUID


class RescheduleRequest(InputModel):
    reason: Reason
    preferred_dates: ShortStr | None = Field(default=None, description="Ex. « jeudi matin »")


class CancelInput(InputModel):
    reason: Reason


class InterviewRead(ORMRead):
    id: uuid.UUID
    application_id: uuid.UUID
    scheduled_at: datetime
    location: str | None
    status: InterviewStatus
    notes: str | None
    created_at: datetime
    updated_at: datetime


class InterviewDetail(InterviewRead):
    evaluators: list[UserBrief]
