import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field

from app.core.enums import Recommendation
from app.core.schemas import InputModel, LongText, ORMRead

Score = Annotated[int, Field(ge=1, le=5)]
OverallScore = Annotated[float, Field(ge=1, le=5, description="Appréciation générale (1-5, échelle à confirmer)")]


# ------------------------------------------------------------- évaluations
class EvaluationCreate(InputModel):
    overall_score: OverallScore | None = None
    recommendation: Recommendation | None = None
    comments: LongText | None = None
    submit: bool = Field(default=False, description="Vrai : soumettre immédiatement (sinon brouillon)")


class EvaluationUpdate(InputModel):
    overall_score: OverallScore | None = None
    recommendation: Recommendation | None = None
    comments: LongText | None = None


class EvaluationRead(ORMRead):
    id: uuid.UUID
    interview_id: uuid.UUID
    evaluator_id: uuid.UUID
    overall_score: float | None
    recommendation: Recommendation | None
    comments: str | None
    submitted_at: datetime | None
    created_at: datetime
    updated_at: datetime


# ------------------------------------------------------- scores par critère
class CriterionScoreItem(InputModel):
    criterion_id: uuid.UUID
    score: Score
    comment: LongText | None = None


class CriterionScoreBatch(InputModel):
    scores: list[CriterionScoreItem] = Field(min_length=1, max_length=50)


class CriterionScoreUpdate(InputModel):
    score: Score | None = None
    comment: LongText | None = None


class CriterionScoreRead(ORMRead):
    id: uuid.UUID
    application_id: uuid.UUID
    criterion_id: uuid.UUID
    author_id: uuid.UUID
    score: int
    comment: str | None
    created_at: datetime


# ---------------------------------------------------------------- synthèse
class EvaluatorScore(BaseModel):
    author_id: uuid.UUID
    author_name: str
    score: int
    comment: str | None


class CriterionSynthesisRead(BaseModel):
    criterion_id: uuid.UUID
    value: str
    is_mandatory: bool
    weight: float | None
    min_score: int | None
    evaluator_scores: list[EvaluatorScore]
    evaluator_average: float | None
    manager_score: int | None
    manager_comment: str | None
    flagged: bool
    flag_reasons: list[str] = Field(description="SCORE_GAP (écart ≥ 2) ou THRESHOLD_SPLIT (de part et d'autre de min_score)")


class EvaluationSummary(BaseModel):
    evaluator_id: uuid.UUID
    evaluator_name: str
    overall_score: float | None
    recommendation: Recommendation | None
    comments: str | None
    submitted_at: datetime | None


class Synthesis(BaseModel):
    application_id: uuid.UUID
    evaluator_weighted_score: float | None = Field(description="Moyenne pondérée (1-5) des évaluateurs")
    manager_weighted_score: float | None = Field(description="Moyenne pondérée (1-5) du manager")
    criteria: list[CriterionSynthesisRead]
    flagged_criteria: list[CriterionSynthesisRead] = Field(
        description="Points à vérifier : critères obligatoires d'abord, puis par poids"
    )
    evaluations: list[EvaluationSummary]
    latest_match_score: float | None = None
    ai_notice: str = "Le score IA est indicatif : la décision appartient à la DRH et au manager."
