"""Identité des candidats. Les CV sont déjà disponibles (CDC p.7) : le recruteur
enregistre les candidats ; il n'y a pas de candidature en ligne (hors périmètre)."""

import uuid

from sqlalchemy import or_
from sqlmodel import Session, select

from app.core.access import OWN_FILE_ROLES, account_of_candidate, get_or_404
from app.core.enums import Role
from app.core.errors import Conflict
from app.core.pagination import PageParams, paginate
from app.core.security import hash_password
from app.db.models import Candidate, User
from app.modules.audit.service import record
from app.modules.candidates.schemas import CandidateCreate, CandidateUpdate


def create_candidate(session: Session, actor: User, data: CandidateCreate) -> Candidate:
    candidate = Candidate(**data.model_dump())
    session.add(candidate)
    record(session, actor, "candidate.created", "candidate", candidate.id, {"email": data.email})
    session.commit()
    session.refresh(candidate)
    return candidate


def list_candidates(session: Session, params: PageParams, search: str | None):
    stmt = select(Candidate)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(
            or_(Candidate.first_name.ilike(like), Candidate.last_name.ilike(like), Candidate.email.ilike(like))
        )
    return paginate(session, stmt, params, order_by=[Candidate.last_name, Candidate.first_name])


def update_candidate(session: Session, actor: User, candidate_id: uuid.UUID, data: CandidateUpdate) -> Candidate:
    candidate = get_or_404(session, Candidate, candidate_id, "Candidat")
    changes = data.model_dump(exclude_unset=True)
    new_email = changes.get("email")
    if new_email and new_email.lower() != candidate.email.lower():
        # Le compte est rattaché par l'email (pas de clé users <-> candidates dans l'ERD) :
        # changer l'email couperait le lien avec l'espace candidat ou employé.
        account = account_of_candidate(session, candidate)
        if account is not None and account.role in OWN_FILE_ROLES:
            raise Conflict("Ce candidat a un compte de connexion : son email ne peut plus être modifié",
                           code="CANDIDATE_HAS_ACCOUNT")
    for key, value in changes.items():
        setattr(candidate, key, value)
    session.add(candidate)
    record(session, actor, "candidate.updated", "candidate", candidate.id, changes)
    session.commit()
    session.refresh(candidate)
    return candidate


def create_account(session: Session, hr: User, candidate_id: uuid.UUID, password: str) -> tuple[Candidate, User]:
    """Crée le compte CANDIDATE (espace candidat, CDC p.7). Le compte est rattaché à la fiche
    par l'email (l'ERD n'a pas de clé users <-> candidates)."""
    candidate = get_or_404(session, Candidate, candidate_id, "Candidat")
    existing = account_of_candidate(session, candidate)
    if existing is not None and existing.role in OWN_FILE_ROLES:
        raise Conflict("Ce candidat a déjà un compte", code="CANDIDATE_ALREADY_HAS_ACCOUNT")
    if existing is not None:
        raise Conflict("Un compte existe déjà avec l'email de ce candidat", code="EMAIL_ALREADY_USED")
    user = User(
        first_name=candidate.first_name,
        last_name=candidate.last_name,
        email=candidate.email.lower(),
        password_hash=hash_password(password),
        role=Role.CANDIDATE,
        is_active=True,
    )
    session.add(user)
    session.flush()
    record(session, hr, "candidate.account_created", "candidate", candidate.id, {"user_id": user.id})
    session.commit()
    session.refresh(candidate)
    session.refresh(user)
    return candidate, user
