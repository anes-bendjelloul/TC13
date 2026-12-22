"""Configuration des tests.

Stratégie :
- Base PostgreSQL RÉELLE et ISOLÉE (TEST_DATABASE_URL, nom obligatoirement en *_test).
- Au début de la session, le schéma public de CETTE base est recréé depuis tests/schema_from_erd.sql.
- Chaque test tourne dans une transaction annulée à la fin (aucune donnée ne persiste).
"""

import os
import tempfile
from pathlib import Path

# Doit précéder l'import de l'application (la configuration est mise en cache).
_STORAGE = tempfile.mkdtemp(prefix="doxa-test-storage-")
os.environ["STORAGE_DIR"] = _STORAGE

from app.core.config import get_settings  # noqa: E402

get_settings.cache_clear()
_settings = get_settings()
TEST_DB_URL = os.environ.get("TEST_DATABASE_URL") or _settings.test_database_url
if not TEST_DB_URL:
    raise RuntimeError("TEST_DATABASE_URL n'est pas défini (voir .env.example)")
os.environ["DATABASE_URL"] = TEST_DB_URL
get_settings.cache_clear()

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlmodel import Session  # noqa: E402

from app.core.enums import Role  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.models import User  # noqa: E402
from app.db.session import get_session  # noqa: E402
from app.main import app  # noqa: E402
from tests.actor import Actor  # noqa: E402

SCHEMA_FILE = Path(__file__).parent / "schema_from_erd.sql"
PASSWORD = "Password123!"


@pytest.fixture(scope="session")
def engine():
    db_name = make_url(TEST_DB_URL).database or ""
    if not db_name.endswith("_test"):
        raise RuntimeError(f"Refus : la base de test doit se terminer par _test (reçu : {db_name!r})")
    eng = create_engine(TEST_DB_URL)
    with eng.begin() as conn:
        conn.exec_driver_sql("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        conn.exec_driver_sql(SCHEMA_FILE.read_text())
    yield eng
    eng.dispose()


@pytest.fixture
def session(engine):
    connection = engine.connect()
    trans = connection.begin()
    sess = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield sess
    finally:
        sess.close()
        trans.rollback()
        connection.close()


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(scope="session")
def password_hash():
    return hash_password(PASSWORD)  # Argon2 est volontairement lent : un seul calcul


@pytest.fixture
def make_user(session, password_hash):
    counter = {"n": 0}

    def _make(role: Role, active: bool = True, email: str | None = None) -> Actor:
        counter["n"] += 1
        user = User(
            first_name=role.value.title(),
            last_name=f"Test{counter['n']}",
            email=email or f"{role.value.lower()}{counter['n']}@doxa-test.dz",
            password_hash=password_hash,
            role=role,
            is_active=active,
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        return Actor(user)

    return _make


class Actors:
    def __init__(self, make_user):
        self.hr = make_user(Role.HR)
        self.manager = make_user(Role.MANAGER)
        self.manager2 = make_user(Role.MANAGER)
        self.recruiter = make_user(Role.RECRUITER)
        self.internal = make_user(Role.INTERNAL_EVALUATOR)
        self.evaluator = make_user(Role.OPERATIONAL_EVALUATOR)
        self.evaluator2 = make_user(Role.OPERATIONAL_EVALUATOR)
        self.outsider_evaluator = make_user(Role.OPERATIONAL_EVALUATOR)


@pytest.fixture
def actors(make_user) -> Actors:
    return Actors(make_user)


@pytest.fixture
def flow(client, actors, make_user, session):
    from tests.flow import Flow

    return Flow(client, actors, make_user, session)
