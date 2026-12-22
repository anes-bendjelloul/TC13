import uuid
from datetime import datetime

from pydantic import Field

from app.core.enums import DocumentType
from app.core.schemas import ORMRead


class DocumentRead(ORMRead):
    """storage_provider, storage_bucket et storage_key ne sont pas exposés (champs internes) :
    le fichier se télécharge via /download."""

    id: uuid.UUID
    candidate_id: uuid.UUID
    application_id: uuid.UUID | None
    document_type: DocumentType
    file_name: str
    mime_type: str | None
    file_size: int | None = Field(description="Taille en octets")
    created_at: datetime
