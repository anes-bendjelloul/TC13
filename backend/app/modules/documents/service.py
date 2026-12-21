import uuid

from sqlalchemy import exists, or_
from sqlmodel import Session, select

from app.core.access import OWN_FILE_ROLES, application_scope, get_or_404, owns_candidate
from app.core.enums import DocumentType, Role
from app.core.errors import BusinessRuleViolation, NotFound
from app.core.pagination import PageParams, paginate
from app.db.models import Application, Candidate, Document, User
from app.modules.audit.service import record
from app.modules.documents import storage


def document_scope(stmt, user: User):
    """Annexe, entretien 4 : l'accès aux CV est limité aux dossiers du périmètre de l'acteur."""
    if user.role in (Role.HR, Role.RECRUITER):
        return stmt
    if user.role in OWN_FILE_ROLES:
        return stmt.where(
            exists(select(Candidate.id).where(Candidate.id == Document.candidate_id, owns_candidate(user)))
        )
    linked_app = application_scope(
        select(Application.id).where(
            Application.candidate_id == Document.candidate_id,
            or_(Document.application_id == Application.id, Application.cv_id == Document.id),
        ),
        user,
    )
    return stmt.where(exists(linked_app))


def get_visible_document(session: Session, user: User, document_id: uuid.UUID) -> Document:
    doc = session.exec(document_scope(select(Document).where(Document.id == document_id), user)).first()
    if doc is None:
        raise NotFound("Document introuvable")
    return doc


def upload(session: Session, actor: User, candidate_id: uuid.UUID, document_type: DocumentType,
           application_id: uuid.UUID | None, file_name: str, fileobj) -> Document:
    candidate = get_or_404(session, Candidate, candidate_id, "Candidat")
    if application_id is not None:
        application = session.get(Application, application_id)
        if application is None or application.candidate_id != candidate.id:
            raise BusinessRuleViolation("La candidature doit appartenir au même candidat")
    storage.check_extension(file_name)
    doc = Document(
        candidate_id=candidate.id,
        application_id=application_id,
        document_type=document_type,
        file_name=storage.safe_file_name(file_name),
        storage_provider=storage.PROVIDER,
        storage_bucket=None,
        storage_key="",
        mime_type=storage.mime_type_for(file_name),
    )
    doc.storage_key = storage.build_key(candidate.id, doc.id, file_name)
    size = storage.save(doc.storage_key, fileobj)
    doc.file_size = size
    try:
        session.add(doc)
        record(session, actor, "document.uploaded", "document", doc.id,
               {"candidate_id": candidate.id, "type": document_type, "size": size})
        session.commit()
    except Exception:
        session.rollback()
        storage.delete(doc.storage_key)  # pas de fichier orphelin si la BD refuse
        raise
    session.refresh(doc)
    return doc


def list_documents(session: Session, user: User, params: PageParams, candidate_id: uuid.UUID | None,
                   application_id: uuid.UUID | None, document_type: DocumentType | None, search: str | None):
    stmt = document_scope(select(Document), user)
    if candidate_id:
        stmt = stmt.where(Document.candidate_id == candidate_id)
    if application_id:
        stmt = stmt.where(Document.application_id == application_id)
    if document_type:
        stmt = stmt.where(Document.document_type == document_type)
    if search:
        stmt = stmt.where(Document.file_name.ilike(f"%{search}%"))
    return paginate(session, stmt, params, order_by=Document.created_at.desc())


def download(session: Session, user: User, document_id: uuid.UUID):
    doc = get_visible_document(session, user, document_id)
    path = storage.path_for(doc.storage_key)
    if not path.is_file():
        raise NotFound("Fichier absent du stockage", code="FILE_MISSING")
    record(session, user, "document.downloaded", "document", doc.id)
    session.commit()
    return doc, path
