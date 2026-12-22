import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import Field, model_validator

from app.core.enums import ContractType, RequestReason, RequestStatus, SkillCategory, SkillFamily, Urgency
from app.core.schemas import InputModel, LongText, NonEmptyStr, ORMRead, ShortStr

Missions = Annotated[list[Annotated[str, Field(min_length=1, max_length=1000)]], Field(max_length=50)]


# ------------------------------------------------------------------ compétences
class SkillCreate(InputModel):
    name: NonEmptyStr
    family: SkillFamily
    category: SkillCategory
    required_level: ShortStr | None = None
    needed_day_one: bool = False
    learnable_after_hiring: bool = False
    learning_time: ShortStr | None = Field(default=None, description="Ex. « 3 semaines »")
    internal_training: bool = False
    justification: LongText | None = None


class SkillUpdate(InputModel):
    name: NonEmptyStr | None = None
    family: SkillFamily | None = None
    category: SkillCategory | None = None
    required_level: ShortStr | None = None
    needed_day_one: bool | None = None
    learnable_after_hiring: bool | None = None
    learning_time: ShortStr | None = None
    internal_training: bool | None = None
    justification: LongText | None = None


class SkillRead(ORMRead):
    id: uuid.UUID
    recruitment_request_id: uuid.UUID
    name: str
    family: SkillFamily
    category: SkillCategory
    required_level: str | None
    needed_day_one: bool
    learnable_after_hiring: bool
    learning_time: str | None
    internal_training: bool
    justification: str | None


# --------------------------------------------------------------------- demandes
class RequestBase(InputModel):
    reason: RequestReason | None = None
    responsibilities: LongText | None = None
    contract_type: ContractType | None = None
    desired_start_date: date | None = None
    urgency: Urgency | None = None
    need_summary: LongText | None = None
    missions: Missions | None = None
    experience_level: ShortStr | None = None
    required_education: ShortStr | None = None
    team_context: LongText | None = None
    constraints: LongText | None = None


class RequestCreate(RequestBase):
    structure_id: uuid.UUID
    title: NonEmptyStr
    number_of_positions: int = Field(ge=1, le=1000)
    skills: list[SkillCreate] = Field(default_factory=list, max_length=100)


class RequestUpdate(RequestBase):
    structure_id: uuid.UUID | None = None
    title: NonEmptyStr | None = None
    number_of_positions: int | None = Field(default=None, ge=1, le=1000)


class ReviewAction(InputModel):
    action: Literal["APPROVE", "REJECT", "REQUEST_CLARIFICATION"]
    comment: LongText | None = None

    @model_validator(mode="after")
    def comment_required(self):
        if self.action != "APPROVE" and not (self.comment and self.comment.strip()):
            raise ValueError("Un commentaire est obligatoire pour refuser ou demander des précisions")
        return self


class RequestRead(ORMRead):
    id: uuid.UUID
    structure_id: uuid.UUID
    manager_id: uuid.UUID
    title: str
    reason: str | None
    number_of_positions: int
    responsibilities: str | None
    contract_type: str | None
    desired_start_date: date | None
    urgency: str | None
    status: RequestStatus
    hr_comment: str | None
    decided_by: uuid.UUID | None
    decision_date: datetime | None
    need_summary: str | None
    missions: list[str] | None
    experience_level: str | None
    required_education: str | None
    team_context: str | None
    constraints: str | None
    created_at: datetime
    updated_at: datetime


class RequestDetail(RequestRead):
    skills: list[SkillRead]
