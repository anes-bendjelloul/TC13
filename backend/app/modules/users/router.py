import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.access import get_or_404
from app.core.deps import CurrentUser, SessionDep, require_roles
from app.core.enums import Role
from app.core.errors import NotFound, error_responses
from app.core.pagination import Page, PageDep, page_response
from app.db.models import User
from app.modules.users import service
from app.modules.users.schemas import PasswordReset, UserCreate, UserRead, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])

HROnly = Annotated[User, Depends(require_roles(Role.HR))]
# Le recruteur et l'évaluateur interne listent les utilisateurs pour affecter des évaluateurs.
UserListers = Annotated[User, Depends(require_roles(Role.HR, Role.RECRUITER, Role.INTERNAL_EVALUATOR))]


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un compte (DRH)",
    description="Il n'y a pas d'inscription publique : la DRH crée les comptes avec leur rôle unique.",
    responses=error_responses(401, 403, 409, 422),
)
def create_user(data: UserCreate, session: SessionDep, actor: HROnly):
    return service.create_user(session, actor, data)


@router.get(
    "",
    response_model=Page[UserRead],
    summary="Lister les utilisateurs",
    responses=error_responses(401, 403, 422),
)
def list_users(
    session: SessionDep,
    _: UserListers,
    params: PageDep,
    role: Role | None = None,
    is_active: bool | None = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
):
    items, total = service.list_users(session, params, role, is_active, search)
    return page_response(items, total, params)


@router.get(
    "/{user_id}",
    response_model=UserRead,
    summary="Consulter un utilisateur (DRH, ou soi-même)",
    responses=error_responses(401, 403, 404, 422),
)
def get_user(user_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    if user.role != Role.HR and user.id != user_id:
        raise NotFound("Utilisateur introuvable")
    return get_or_404(session, User, user_id, "Utilisateur")


@router.patch(
    "/{user_id}",
    response_model=UserRead,
    summary="Modifier un compte : nom, rôle, activation (DRH)",
    description="Désactiver un compte (is_active=false) bloque immédiatement ses jetons.",
    responses=error_responses(401, 403, 404, 422),
)
def update_user(user_id: uuid.UUID, data: UserUpdate, session: SessionDep, actor: HROnly):
    return service.update_user(session, actor, user_id, data)


@router.post(
    "/{user_id}/reset-password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Réinitialiser le mot de passe d'un compte (DRH)",
    responses=error_responses(401, 403, 404, 422),
)
def reset_password(user_id: uuid.UUID, data: PasswordReset, session: SessionDep, actor: HROnly):
    service.reset_password(session, actor, user_id, data.new_password)
