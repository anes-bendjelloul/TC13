from typing import Annotated

from pydantic import BaseModel, EmailStr, StringConstraints

from app.core.schemas import InputModel
from app.modules.users.schemas import Password, UserRead


class LoginRequest(InputModel):
    email: EmailStr
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserRead


class ChangePasswordRequest(InputModel):
    current_password: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    new_password: Password
