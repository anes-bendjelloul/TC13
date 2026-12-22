import uuid

from sqlalchemy import or_
from sqlmodel import Session, select

from app.core.access import get_or_404
from app.core.enums import Role
from app.core.errors import BusinessRuleViolation, Conflict
from app.core.pagination import PageParams, paginate
from app.core.security import hash_password
from app.db.models import User
from app.modules.audit.service import record
from app.modules.users.schemas import UserCreate, UserUpdate


def get_by_email(session: Session, email: str) -> User | None:
    return session.exec(select(User).where(User.email == email.lower())).first()


def active_user_ids_by_role(session: Session, role: Role) -> list[uuid.UUID]:
    """Identifiants des comptes actifs d'un rôle (ex. toute la DRH, pour une notification)."""
    return list(session.exec(select(User.id).where(User.role == role, User.is_active.is_(True))))


def create_user(session: Session, actor: User, data: UserCreate) -> User:
    if get_by_email(session, data.email):
        raise Conflict("Un compte existe déjà avec cet email", code="EMAIL_ALREADY_USED")
    user = User(
        first_name=data.first_name,
        last_name=data.last_name,
        email=data.email,
        password_hash=hash_password(data.password),
        role=data.role,
        is_active=True,
    )
    session.add(user)
    record(session, actor, "user.created", "user", user.id, {"role": data.role, "email": data.email})
    session.commit()
    session.refresh(user)
    return user


def list_users(
    session: Session,
    params: PageParams,
    role: Role | None = None,
    is_active: bool | None = None,
    search: str | None = None,
):
    stmt = select(User)
    if role:
        stmt = stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)
    if search:
        like = f"%{search.lower()}%"
        stmt = stmt.where(
            or_(User.email.ilike(like), User.first_name.ilike(like), User.last_name.ilike(like))
        )
    return paginate(session, stmt, params, order_by=[User.last_name, User.first_name])


def update_user(session: Session, actor: User, user_id: uuid.UUID, data: UserUpdate) -> User:
    user = get_or_404(session, User, user_id, "Utilisateur")
    changes = data.model_dump(exclude_unset=True)
    if user.id == actor.id and (
        ("is_active" in changes and changes["is_active"] is False)
        or ("role" in changes and changes["role"] != actor.role)
    ):
        raise BusinessRuleViolation("Vous ne pouvez pas désactiver votre propre compte ni changer votre rôle")
    for key, value in changes.items():
        setattr(user, key, value)
    session.add(user)
    record(session, actor, "user.updated", "user", user.id, changes)
    session.commit()
    session.refresh(user)
    return user


def reset_password(session: Session, actor: User, user_id: uuid.UUID, new_password: str) -> None:
    user = get_or_404(session, User, user_id, "Utilisateur")
    user.password_hash = hash_password(new_password)
    session.add(user)
    record(session, actor, "user.password_reset", "user", user.id)
    session.commit()
