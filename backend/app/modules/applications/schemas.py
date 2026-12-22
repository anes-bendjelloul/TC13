import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.core.enums import ApplicationStatus
from app.core.schemas import InputModel, LongText, ORMRead, Reason


class ApplicationCreate(InputModel):
    candidate_id: uuid.UUID
    job_posting_id: uuid.UUID
    cv_id: uuid.UUID | None = None
    applied_at: datetime | None = None


class CVUpdate(InputModel):
    cv_id: uuid.UUID


class ScreeningDecision(InputModel):
    """CDC étape 6 : le recruteur décide et consigne les motifs de son choix."""

    decision: Literal["SHORTLIST", "REJECT"]
    reason: Reason


class ReasonInput(InputModel):
    reason: Reason


class ForwardToHR(InputModel):
    summary: LongText | None = None


class CandidateBrief(ORMRead):
    id: uuid.UUID
    first_name: str
    last_name: str
    email: str


class ApplicationRead(ORMRead):
    id: uuid.UUID
    candidate_id: uuid.UUID
    job_posting_id: uuid.UUID
    cv_id: uuid.UUID | None
    status: ApplicationStatus
    applied_at: datetime
    created_at: datetime
    updated_at: datetime


class ApplicationListItem(ApplicationRead):
    candidate: CandidateBrief | None = None


class ApplicationDetail(ApplicationListItem):
    job_posting_title: str
    latest_match_score: float | None = None
    latest_match_at: datetime | None = None


class Ack(BaseModel):
    message: str
