import uuid

from sqlmodel import Session, select

from app.core.access import get_or_404
from app.core.errors import BusinessRuleViolation
from app.core.pagination import PageParams, paginate
from app.db.models import Structure, User
from app.modules.audit.service import record
from app.modules.structures.schemas import StructureCreate, StructureUpdate


def _check_parent(session: Session, structure_id: uuid.UUID | None, parent_id: uuid.UUID | None) -> None:
    if parent_id is None:
        return
    parent = session.get(Structure, parent_id)
    if parent is None:
        raise BusinessRuleViolation("Structure parente introuvable")
    # Refuser les cycles : on remonte les parents depuis le parent choisi.
    current = parent
    while current is not None:
        if structure_id is not None and current.id == structure_id:
            raise BusinessRuleViolation("Une structure ne peut pas être sa propre ancêtre")
        current = session.get(Structure, current.parent_structure_id) if current.parent_structure_id else None


def create_structure(session: Session, actor: User, data: StructureCreate) -> Structure:
    _check_parent(session, None, data.parent_structure_id)
    structure = Structure(**data.model_dump())
    session.add(structure)
    record(session, actor, "structure.created", "structure", structure.id, {"name": data.name})
    session.commit()
    session.refresh(structure)
    return structure


def update_structure(session: Session, actor: User, structure_id: uuid.UUID, data: StructureUpdate) -> Structure:
    structure = get_or_404(session, Structure, structure_id, "Structure")
    changes = data.model_dump(exclude_unset=True)
    if "parent_structure_id" in changes:
        _check_parent(session, structure.id, changes["parent_structure_id"])
    for key, value in changes.items():
        setattr(structure, key, value)
    session.add(structure)
    record(session, actor, "structure.updated", "structure", structure.id, changes)
    session.commit()
    session.refresh(structure)
    return structure


def list_structures(session: Session, params: PageParams, parent_id: uuid.UUID | None = None, search: str | None = None):
    stmt = select(Structure)
    if parent_id:
        stmt = stmt.where(Structure.parent_structure_id == parent_id)
    if search:
        stmt = stmt.where(Structure.name.ilike(f"%{search}%"))
    return paginate(session, stmt, params, order_by=Structure.name)
