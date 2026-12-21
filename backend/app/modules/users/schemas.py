import uuid
from datetime import datetime
from typing import Annotated

from pydantic import EmailStr, StringConstraints, field_validator

from app.core.enums import Role
from app.core.schemas import InputModel, NonEmptyStr, ORMRead

Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


class UserCreate(InputModel):
    first_name: NonEmptyStr
    last_name: NonEmptyStr
    email: EmailStr
    password: Password
    role: Role

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: str) -> str:  # ERD : email unique et en minuscules
        return v.lower()


class UserUpdate(InputModel):
    first_name: NonEmptyStr | None = None
    last_name: NonEmptyStr | None = None
    role: Role | None = None
    is_active: bool | None = None


class PasswordReset(InputModel):
    new_password: Password


class UserRead(ORMRead):
    id: uuid.UUID
    first_name: str
    last_name: str
    email: str
    role: Role
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UserBrief(ORMRead):
    id: uuid.UUID
    first_name: str
    last_name: str
    role: Role
