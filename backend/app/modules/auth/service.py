from sqlmodel import Session

from app.core.errors import BusinessRuleViolation, Forbidden, Unauthorized
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import User
from app.modules.audit.service import record
from app.modules.users.service import get_by_email


def login(session: Session, email: str, password: str) -> tuple[str, int, User]:
    user = get_by_email(session, email)
    # Même message pour un email inconnu ou un mauvais mot de passe : ne révèle pas les comptes existants.
    if user is None or not verify_password(password, user.password_hash):
        raise Unauthorized("Email ou mot de passe incorrect", code="INVALID_CREDENTIALS")
    if not user.is_active:
        raise Forbidden("Compte désactivé", code="ACCOUNT_DISABLED")
    token, expires_in = create_access_token(user.id, user.role)
    return token, expires_in, user


def change_password(session: Session, user: User, current: str, new: str) -> None:
    if not verify_password(current, user.password_hash):
        raise Unauthorized("Mot de passe actuel incorrect", code="INVALID_CREDENTIALS")
    if current == new:
        raise BusinessRuleViolation("Le nouveau mot de passe doit être différent de l'actuel")
    user.password_hash = hash_password(new)
    session.add(user)
    record(session, user, "user.password_changed", "user", user.id)
    session.commit()
