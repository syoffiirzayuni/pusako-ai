from pydantic import BaseModel, Field, field_validator
from typing import Literal

from app.schemas import ClarificationQuestion


class RanjiPerson(BaseModel):
    name: str
    gender: Literal[
        "laki-laki",
        "perempuan",
        "tidak_diketahui"
    ] = "tidak_diketahui"
    relationship_to_user: str | None = None
    mother_name: str | None = None
    father_name: str | None = None
    evidence: str


class RanjiAsset(BaseModel):
    name: str
    asset_type: str | None = None
    reported_owner: str | None = None
    evidence: str


class RanjiRelationship(BaseModel):
    person_1: str
    person_2: str
    relationship: str
    evidence: str


class RanjiExtractionRequest(BaseModel):
    story: str = Field(
        min_length=10,
        description="Cerita pengguna mengenai silsilah keluarga"
    )

    @field_validator("story")
    @classmethod
    def validate_story(cls, value):
        value = value.strip()
        if len(value) < 10:
            raise ValueError("Cerita keluarga minimal 10 karakter.")
        return value


class RanjiExtractionResponse(BaseModel):
    summary: str
    people: list[RanjiPerson] = Field(default_factory=list)
    assets: list[RanjiAsset] = Field(default_factory=list)
    relationships: list[RanjiRelationship] = Field(default_factory=list)
    clarification_questions: list[ClarificationQuestion] = Field(default_factory=list)
    uncertain_points: list[str] = Field(default_factory=list)