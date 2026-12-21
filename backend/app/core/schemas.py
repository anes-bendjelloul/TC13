"""Bases communes des schémas Pydantic (distincts des modèles SQLModel)."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


class ORMRead(BaseModel):
    """Schéma de sortie construit depuis un objet SQLModel."""

    model_config = ConfigDict(from_attributes=True)


class InputModel(BaseModel):
    """Schéma d'entrée : refuse les champs inconnus (évite les fautes silencieuses)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


NonEmptyStr = Annotated[str, StringConstraints(min_length=1, max_length=255, strip_whitespace=True)]
ShortStr = Annotated[str, StringConstraints(max_length=255, strip_whitespace=True)]
LongText = Annotated[str, StringConstraints(max_length=10000)]
Reason = Annotated[str, StringConstraints(min_length=3, max_length=5000, strip_whitespace=True)]
