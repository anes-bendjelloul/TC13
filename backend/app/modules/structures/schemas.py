import uuid
from datetime import datetime

from app.core.schemas import InputModel, LongText, NonEmptyStr, ORMRead


class StructureCreate(InputModel):
    name: NonEmptyStr
    description: LongText | None = None
    parent_structure_id: uuid.UUID | None = None


class StructureUpdate(InputModel):
    name: NonEmptyStr | None = None
    description: LongText | None = None
    parent_structure_id: uuid.UUID | None = None


class StructureRead(ORMRead):
    id: uuid.UUID
    name: str
    description: str | None
    parent_structure_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
