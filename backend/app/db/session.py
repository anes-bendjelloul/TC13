"""Connexion à PostgreSQL. Aucune création de table ici (schéma géré par l'équipe BD)."""

from collections.abc import Iterator

from sqlmodel import Session, create_engine

from app.core.config import get_settings

engine = create_engine(get_settings().database_url, pool_pre_ping=True)


def get_session() -> Iterator[Session]:
    """Une session par requête HTTP. Les services font un seul commit par opération métier."""
    with Session(engine) as session:
        yield session
