import uuid
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.core.enums import ContractType, DistributionChannel, DocumentType, JobPostingStatus
from app.core.schemas import InputModel, LongText, NonEmptyStr, ORMRead, ShortStr

Synonyms = Annotated[list[Annotated[str, Field(min_length=1, max_length=100)]], Field(max_length=50)]
MinScore = Annotated[int, Field(ge=1, le=5)]


# ------------------------------------------------------------------- offres
class PostingCreate(InputModel):
    recruitment_request_id: uuid.UUID
    title: NonEmptyStr | None = Field(default=None, description="Par défaut : titre de la demande")
    description: LongText | None = None
    responsibilities: LongText | None = Field(default=None, description="Par défaut : responsabilités de la demande")
    location: ShortStr | None = None
    contract_type: ContractType | None = Field(default=None, description="Par défaut : contrat de la demande")
    required_documents: list[DocumentType] = Field(default_factory=lambda: [DocumentType.CV], max_length=10)
    distribution_channels: list[DistributionChannel] = Field(default_factory=list, max_length=10)
    closing_date: date | None = None


class PostingUpdate(InputModel):
    title: NonEmptyStr | None = None
    description: LongText | None = None
    responsibilities: LongText | None = None
    location: ShortStr | None = None
    contract_type: ContractType | None = None
    required_documents: list[DocumentType] | None = Field(default=None, max_length=10)
    distribution_channels: list[DistributionChannel] | None = Field(default=None, max_length=10)
    closing_date: date | None = None


class PostingReview(InputModel):
    action: Literal["APPROVE", "REQUEST_CHANGES"]
    comment: LongText | None = None

    @model_validator(mode="after")
    def comment_required(self):
        if self.action == "REQUEST_CHANGES" and not (self.comment and self.comment.strip()):
            raise ValueError("Un commentaire est obligatoire pour demander des modifications")
        return self


class PostingRead(ORMRead):
    id: uuid.UUID
    recruitment_request_id: uuid.UUID
    created_by: uuid.UUID
    approved_by: uuid.UUID | None
    title: str
    description: str | None
    responsibilities: str | None
    location: str | None
    contract_type: str | None
    required_documents: list[str] | None
    distribution_channels: list[str] | None
    closing_date: date | None
    status: JobPostingStatus
    version: int
    weights_validated_by: uuid.UUID | None
    weights_validated_at: datetime | None
    created_at: datetime
    updated_at: datetime


# ----------------------------------------------------------------- critères
class CriterionCreate(InputModel):
    requirement_id: uuid.UUID | None = Field(default=None, description="Compétence (job_skills) d'origine")
    category: ShortStr | None = None
    value: Annotated[str, Field(min_length=1, max_length=2000)]
    synonyms: Synonyms = Field(default_factory=list)
    is_mandatory: bool = False
    minimum_level: ShortStr | None = None
    min_score: MinScore | None = Field(default=None, description="Seuil (1-5) des critères obligatoires")


class CriterionUpdate(InputModel):
    category: ShortStr | None = None
    value: Annotated[str, Field(min_length=1, max_length=2000)] | None = None
    synonyms: Synonyms | None = None
    is_mandatory: bool | None = None
    minimum_level: ShortStr | None = None
    min_score: MinScore | None = None


class CriterionRead(ORMRead):
    id: uuid.UUID
    job_posting_id: uuid.UUID
    requirement_id: uuid.UUID | None
    category: str | None
    value: str
    synonyms: list[str] | None
    is_mandatory: bool
    weight: float | None
    minimum_level: str | None
    min_score: int | None
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------- AHP
class AHPInput(InputModel):
    criteria_ids: list[uuid.UUID] = Field(min_length=1, max_length=15,
                                          description="Ordre des lignes et colonnes de la matrice")
    matrix: list[list[Annotated[float, Field(gt=0)]]] = Field(
        description="matrix[i][j] : importance de criteria_ids[i] par rapport à criteria_ids[j] (1/9 à 9)"
    )


class AHPRead(BaseModel):
    criteria_ids: list[uuid.UUID]
    matrix: list[list[float]]
    weights: dict[str, float]
    lambda_max: float
    consistency_index: float
    consistency_ratio: float
    is_consistent: bool
    validated: bool
    weights_validated_by: uuid.UUID | None = None
    weights_validated_at: datetime | None = None
    locked: bool


class PostingDetail(PostingRead):
    criteria: list[CriterionRead]
    ahp: dict[str, Any] | None = Field(default=None, description="Matrice AHP, poids, CR")
    locked: bool = Field(description="Vrai dès le premier score : critères, poids et seuils sont figés")
