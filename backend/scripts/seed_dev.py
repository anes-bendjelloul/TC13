"""Crée les comptes de démonstration utilisés par la collection Bruno (un par rôle).

    python -m scripts.seed_dev

- N'insère que des LIGNES dans la table users : aucune modification de schéma.
- Idempotent : un compte déjà présent (même email) est ignoré.
- Refuse de tourner si le nom de la base ne contient pas « dev » ou « test »
  (protection contre une exécution sur une base réelle). Option --force pour passer outre.
- Mots de passe de DÉVELOPPEMENT uniquement, identiques à bruno/environments/local.bru.
"""

import sys

from sqlalchemy.engine import make_url
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.enums import Role
from app.core.security import hash_password
from app.db.models import User
from app.db.session import engine

DEV_PASSWORD = "DevPassword123!"

ACCOUNTS = [
    ("Samira", "DRH", "drh@dev.doxa.dz", Role.HR),
    ("Nassim", "Manager", "manager@dev.doxa.dz", Role.MANAGER),
    ("Karim", "Manager2", "manager2@dev.doxa.dz", Role.MANAGER),
    ("Inès", "Recruteuse", "recruiter@dev.doxa.dz", Role.RECRUITER),
    ("Yacine", "EvalInterne", "internal@dev.doxa.dz", Role.INTERNAL_EVALUATOR),
    ("Mehdi", "Evaluateur", "evaluator@dev.doxa.dz", Role.OPERATIONAL_EVALUATOR),
    ("Lina", "Evaluatrice2", "evaluator2@dev.doxa.dz", Role.OPERATIONAL_EVALUATOR),
]


def main() -> None:
    db = make_url(get_settings().database_url).database or ""
    if "dev" not in db and "test" not in db and "--force" not in sys.argv:
        sys.exit(f"Refus : la base « {db} » ne ressemble pas à une base de dev/test (utiliser --force).")
    pwd_hash = hash_password(DEV_PASSWORD)
    created = 0
    with Session(engine) as session:
        for first, last, email, role in ACCOUNTS:
            if session.exec(select(User).where(User.email == email)).first():
                continue
            session.add(User(first_name=first, last_name=last, email=email, password_hash=pwd_hash, role=role))
            created += 1
        session.commit()
    print(f"{created} compte(s) créé(s) dans « {db} ». Mot de passe de dev : {DEV_PASSWORD}")


if __name__ == "__main__":
    main()
