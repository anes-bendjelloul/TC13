from fastapi import APIRouter, status

from app.core.deps import CurrentUser, SessionDep
from app.core.errors import error_responses
from app.modules.auth import service
from app.modules.auth.schemas import ChangePasswordRequest, LoginRequest, TokenResponse
from app.modules.users.schemas import UserRead

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Se connecter",
    description="Renvoie un jeton JWT à placer dans l'en-tête `Authorization: Bearer <jeton>`.",
    responses=error_responses(401, 403, 422),
)
def login(data: LoginRequest, session: SessionDep):
    token, expires_in, user = service.login(session, data.email, data.password)
    return TokenResponse(access_token=token, expires_in=expires_in, user=UserRead.model_validate(user))


@router.get("/me", response_model=UserRead, summary="Profil de l'utilisateur connecté", responses=error_responses(401, 403))
def me(user: CurrentUser):
    return user


@router.post(
    "/change-password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Changer son mot de passe",
    responses=error_responses(401, 403, 422),
)
def change_password(data: ChangePasswordRequest, session: SessionDep, user: CurrentUser):
    service.change_password(session, user, data.current_password, data.new_password)
