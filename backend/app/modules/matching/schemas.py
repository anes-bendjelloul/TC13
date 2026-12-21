import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.core.enums import ApplicationStatus
from app.core.schemas import InputModel, NonEmptyStr, ORMRead

ADVISORY = "Score indicatif calculé par l'IA : il ne décide jamais d'une présélection ni d'une embauche."


class MatchAssessmentCreate(InputModel):
    score: float = Field(ge=0, le=100, description="Score de correspondance (0-100, échelle à confirmer)")
    scoring_version: NonEmptyStr = Field(description="Version du modèle ou de l'algorithme, ex. « rag-v1 »")
    explanation: dict[str, Any] | list[Any] | None = Field(
        default=None, description="Justification : passages du CV cités, critères satisfaits"
    )
    criteria_snapshot: list[dict[str, Any]] | None = Field(
        default=None, description="Par défaut, le backend fige l'état actuel des critères de l'offre"
    )


class MatchAssessmentRead(ORMRead):
    id: uuid.UUID
    application_id: uuid.UUID
    score: float
    scoring_version: str
    criteria_snapshot: Any | None
    explanation: Any | None
    created_at: datetime


class RankingItem(BaseModel):
    application_id: uuid.UUID
    candidate_id: uuid.UUID
    candidate_name: str
    status: ApplicationStatus
    score: float | None
    scoring_version: str | None
    assessed_at: datetime | None


class Ranking(BaseModel):
    job_posting_id: uuid.UUID
    advisory_notice: str = ADVISORY
    items: list[RankingItem]
