from app.core.security import create_access_token
from app.db.models import User


class Actor:
    """Un utilisateur de test et ses en-têtes d'authentification."""

    def __init__(self, user: User):
        self.user = user
        self.id = str(user.id)
        token, _ = create_access_token(user.id, user.role)
        self.token = token
        self.h = {"Authorization": f"Bearer {token}"}
