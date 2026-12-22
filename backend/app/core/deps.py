"""Dépendances FastAPI : session BD, utilisateur courant, contrôle des rôles."""

import uuid
from collections.abc import Callable
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session

from app.core.enums import Role
from app.core.errors import Forbidden, Unauthorized
from app.core.security import decode_access_token
from app.db.models import User
from app.db.session import get_session

SessionDep = Annotated[Session, Depends(get_session)]

_bearer = HTTPBearer(auto_error=False, description="Jeton JWT obtenu via POST /api/v1/auth/login")


def get_current_user(
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise Unauthorized("Authentification requise")
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise Unauthorized("Jeton invalide ou expiré") from None
    user = session.get(User, user_id)
    if user is None:
        raise Unauthorized("Jeton invalide ou expiré")
    if not user.is_active:
        raise Forbidden("Compte désactivé", code="ACCOUNT_DISABLED")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: Role) -> Callable[..., User]:
    """Dépendance qui autorise uniquement les rôles listés."""
    allowed = {r.value for r in roles}

    def checker(user: CurrentUser) -> User:
        if user.role not in allowed:
            raise Forbidden(f"Action réservée aux rôles : {', '.join(sorted(allowed))}")
        return user

    return checker
