
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class Person(BaseModel):
    name: str = Field(
        description="Nama orang yang disebutkan dalam cerita"
    )

    relationship_to_user: str | None = Field(
        default=None,
        description="Hubungan orang tersebut dengan pencerita"
    )

    evidence: str


class FamilyRelationship(BaseModel):
    person_1: str
    person_2: str
    relationship: str
    evidence: str


class Asset(BaseModel):
    name: str
    name_evidence: str | None = None

    origin: str | None = None
    origin_evidence: str | None = None

    reported_owner: str | None = None
    reported_owner_evidence: str | None = None

    manager: str | None = None
    manager_evidence: str | None = None

    evidence: str

    @model_validator(mode="after")
    def clear_evidence_for_missing_attributes(self):
        if self.origin is None:
            self.origin_evidence = None

        if self.reported_owner is None:
            self.reported_owner_evidence = None

        if self.manager is None:
            self.manager_evidence = None

        return self


class ReportedFact(BaseModel):
    category: Literal[
        "person",
        "relationship",
        "asset",
        "ownership",
        "origin",
        "management",
        "other"
    ]

    statement: str
    evidence: str


class ClarificationQuestion(BaseModel):
    question: str
    reason: str


class ExtractionRequest(BaseModel):
    story: str = Field(
        min_length=10,
        description="Cerita pengguna mengenai keluarga dan harta"
    )


class PusakoAssessment(BaseModel):
    classification: Literal[
        "pusako_tinggi",
        "pusako_randah",
        "belum_dapat_ditentukan"
    ]

    reason: str

    supporting_information: list[str] = Field(
        default_factory=list
    )

    missing_information: list[str] = Field(
        default_factory=list
    )

    reference_basis: list[str] = Field(
        default_factory=list
    )


class ExtractionResponse(BaseModel):
    summary: str

    people: list[Person] = Field(
        default_factory=list
    )

    relationships: list[FamilyRelationship] = Field(
        default_factory=list
    )

    assets: list[Asset] = Field(
        default_factory=list
    )

    reported_facts: list[ReportedFact] = Field(
        default_factory=list
    )

    clarification_questions: list[ClarificationQuestion] = Field(
        default_factory=list
    )

    uncertain_points: list[str] = Field(
        default_factory=list
    )

    pusako_assessment: PusakoAssessment


class RAGSource(BaseModel):
    chunk_id: str
    source_code: str | None = None
    source_filename: str
    page_number: int | None = None
    block_index: int | None = None


class RAGResponse(BaseModel):
    answer: str = Field(
        description="Jawaban berdasarkan konteks referensi knowledge base"
    )

    sources: list[RAGSource] = Field(
        default_factory=list,
        description="Daftar sumber referensi yang digunakan"
    )

    insufficient_context: bool = Field(
        default=False,
        description="True jika referensi tidak cukup untuk menjawab"
    )

    clarification_needed: bool = Field(
        default=False,
        description="True jika diperlukan informasi tambahan dari pengguna"
    )
