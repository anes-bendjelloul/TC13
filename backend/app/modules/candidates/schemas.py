import uuid
from datetime import datetime
from typing import Annotated

from pydantic import EmailStr, Field, field_validator

from app.core.schemas import InputModel, NonEmptyStr, ORMRead
from app.modules.users.schemas import Password

Phone = Annotated[str, Field(min_length=6, max_length=30, pattern=r"^[0-9+()\-\s.]+$")]


class CandidateCreate(InputModel):
    first_name: NonEmptyStr
    last_name: NonEmptyStr
    email: EmailStr
    phone_number: Phone | None = None

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: str) -> str:
        return v.lower()


class CandidateUpdate(InputModel):
    first_name: NonEmptyStr | None = None
    last_name: NonEmptyStr | None = None
    email: EmailStr | None = None
    phone_number: Phone | None = None

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: str | None) -> str | None:
        return v.lower() if v else v


class CandidateAccountCreate(InputModel):
    password: Password


class CandidateRead(ORMRead):
    id: uuid.UUID
    first_name: str
    last_name: str
    email: str
    phone_number: str | None
    created_at: datetime
    updated_at: datetime


class CandidateAccountRead(CandidateRead):
    """Réponse de la création du compte : la fiche + l'id du compte créé (rattaché par l'email)."""

    user_id: uuid.UUID
