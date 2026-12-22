import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import FileResponse

from app.core.deps import CurrentUser, SessionDep, require_roles
from app.core.enums import DocumentType, Role
from app.core.errors import error_responses
from app.core.pagination import Page, PageDep, page_response
from app.db.models import User
from app.modules.documents import service
from app.modules.documents.schemas import DocumentRead

router = APIRouter(prefix="/documents", tags=["documents"])

RecruiterOrHR = Annotated[User, Depends(require_roles(Role.RECRUITER, Role.HR))]
E = error_responses


@router.post("", response_model=DocumentRead, status_code=status.HTTP_201_CREATED,
             summary="Déposer un document : CV, lettre, diplôme (recruteur, DRH)",
             description="Formulaire multipart. Extensions autorisées : pdf, doc, docx, odt, txt, png, jpg. "
             "Taille maximale : MAX_UPLOAD_MB.",
             responses=E(400, 401, 403, 404, 422))
def upload_document(
    session: SessionDep,
    actor: RecruiterOrHR,
    candidate_id: Annotated[uuid.UUID, Form()],
    document_type: Annotated[DocumentType, Form()],
    file: Annotated[UploadFile, File(description="Fichier à déposer")],
    application_id: Annotated[uuid.UUID | None, Form()] = None,
):
    return service.upload(session, actor, candidate_id, document_type, application_id,
                          file.filename or "document", file.file)


@router.get("", response_model=Page[DocumentRead], summary="Rechercher des documents (dans son périmètre)",
            responses=E(401, 422))
def list_documents(session: SessionDep, user: CurrentUser, params: PageDep,
                   candidate_id: uuid.UUID | None = None, application_id: uuid.UUID | None = None,
                   document_type: DocumentType | None = None,
                   search: Annotated[str | None, Query(max_length=100, description="Nom de fichier")] = None):
    items, total = service.list_documents(session, user, params, candidate_id, application_id, document_type, search)
    return page_response(items, total, params)


@router.get("/{document_id}", response_model=DocumentRead, summary="Métadonnées d'un document",
            responses=E(401, 404, 422))
def get_document(document_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    return service.get_visible_document(session, user, document_id)


@router.get("/{document_id}/download", response_class=FileResponse, summary="Télécharger le fichier",
            description="Chaque téléchargement est tracé dans le journal d'audit.",
            responses={200: {"content": {"application/octet-stream": {}}}, **E(401, 404, 422)})
def download_document(document_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    doc, path = service.download(session, user, document_id)
    return FileResponse(path, filename=doc.file_name, media_type=doc.mime_type or "application/octet-stream")
