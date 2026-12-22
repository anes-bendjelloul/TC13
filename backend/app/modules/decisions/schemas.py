import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field, model_validator

from app.core.enums import DecisionType
from app.core.schemas import InputModel, LongText, ORMRead, Reason


class DecisionCreate(InputModel):
    decision: Literal["HIRE", "REJECT"]
    reason: LongText | None = None

    @model_validator(mode="after")
    def reason_for_reject(self):
        if self.decision == "REJECT" and not (self.reason and self.reason.strip()):
            raise ValueError("Le motif est obligatoire pour une décision REJECT")
        return self


class NoHireDecision(InputModel):
    reason: Reason = Field(description="Motif obligatoire, enregistré sur chaque candidature")


class DecisionRead(ORMRead):
    id: uuid.UUID
    application_id: uuid.UUID
    decided_by: uuid.UUID
    decision: DecisionType
    reason: str | None
    decided_at: datetime
    manager_approved_by: uuid.UUID | None
    manager_approved_at: datetime | None


class DecisionDetail(DecisionRead):
    is_final: bool = Field(description="Validée par la DRH ET le manager")
    is_current: bool = Field(description="Décision la plus récente de la candidature")
    employee_id: uuid.UUID | None = Field(default=None, description="Profil employé créé à l'embauche")
