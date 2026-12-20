from typing import Literal

from pydantic import BaseModel, Field, field_validator


ClassificationLabel = Literal[
    "pusako_tinggi",
    "pusako_randah",
    "belum_dapat_ditentukan",
]


class ClarificationQuestion(BaseModel):
    question: str
    reason: str


class ClassificationRequest(BaseModel):
    story: str = Field(
        min_length=10,
        max_length=20000,
        description="Cerita pengguna mengenai asal-usul dan riwayat aset keluarga",
    )

    @field_validator("story")
    @classmethod
    def validate_story(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 10:
            raise ValueError("Cerita aset minimal 10 karakter.")
        return value


class AssetFact(BaseModel):
    fact: str
    user_evidence: str


class SourceQuote(BaseModel):
    chunk_id: str
    quote: str


class ConditionEvidence(BaseModel):
    condition: str
    explanation: str
    user_evidence: list[str] = Field(default_factory=list)
    source_evidence: list[SourceQuote] = Field(default_factory=list)


class ClassificationSource(BaseModel):
    chunk_id: str
    source_code: str | None = None
    source_filename: str
    page_number: int | None = None
    block_type: str | None = None
    block_index: int | None = None
    supporting_quote: str
    scope: str | None = None
    scope_limitation: str | None = None


class ClassificationResponse(BaseModel):
    classification: ClassificationLabel
    summary: str
    asset_facts: list[AssetFact] = Field(default_factory=list)
    fulfilled_conditions: list[ConditionEvidence] = Field(default_factory=list)
    unfulfilled_conditions: list[ConditionEvidence] = Field(default_factory=list)
    unknown_conditions: list[ConditionEvidence] = Field(default_factory=list)
    reasoning: str
    sources: list[ClassificationSource] = Field(default_factory=list)
    clarification_questions: list[ClarificationQuestion] = Field(
        default_factory=list
    )
    insufficient_evidence: bool


class AssistantRequest(BaseModel):
    question: str = Field(
        min_length=3,
        max_length=4000,
        description="Pertanyaan pengguna mengenai adat dan harto pusako",
    )

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Pertanyaan minimal 3 karakter.")
        return value


class AssistantSource(BaseModel):
    chunk_id: str
    source_code: str | None = None
    source_filename: str
    page_number: int | None = None
    block_type: str | None = None
    block_index: int | None = None
    supporting_quote: str


class AssistantResponse(BaseModel):
    answer: str
    sources: list[AssistantSource] = Field(default_factory=list)
    needs_clarification: bool = False
    clarifying_questions: list[str] = Field(default_factory=list)
    insufficient_context: bool = False
