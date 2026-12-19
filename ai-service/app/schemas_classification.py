from typing import Literal

from pydantic import BaseModel, Field

from app.schemas import ClarificationQuestion


Classification = Literal[
    "pusako_tinggi",
    "pusako_randah",
    "belum_dapat_ditentukan",
]


class ClassificationRequest(BaseModel):
    story: str = Field(
        min_length=10,
        max_length=20000,
        description="Cerita pengguna mengenai asal-usul dan riwayat aset keluarga",
    )


class AssetFact(BaseModel):
    fact: str = Field(description="Fakta aset yang dinyatakan pengguna")
    user_evidence: str = Field(
        description="Kutipan persis dari cerita pengguna yang mendukung fakta",
    )


class SourceQuote(BaseModel):
    chunk_id: str = Field(description="ID chunk sumber yang ditemukan oleh retrieval")
    quote: str = Field(description="Kutipan persis yang mendukung kondisi")


class ConditionEvidence(BaseModel):
    condition: str = Field(
        description="Kondisi yang secara eksplisit didukung oleh referensi",
    )
    explanation: str = Field(
        description="Penjelasan singkat status kondisi tanpa menambah aturan",
    )
    user_evidence: list[str] = Field(
        default_factory=list,
        description="Kutipan persis dari cerita pengguna; kosong bila faktanya belum diketahui",
    )
    source_evidence: list[SourceQuote] = Field(
        default_factory=list,
        description="Kutipan dari konteks retrieval yang mendasari kondisi",
    )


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
    classification: Classification
    summary: str
    asset_facts: list[AssetFact] = Field(default_factory=list)
    fulfilled_conditions: list[ConditionEvidence] = Field(default_factory=list)
    unfulfilled_conditions: list[ConditionEvidence] = Field(default_factory=list)
    unknown_conditions: list[ConditionEvidence] = Field(default_factory=list)
    reasoning: str
    sources: list[ClassificationSource] = Field(default_factory=list)
    clarification_questions: list[ClarificationQuestion] = Field(
        default_factory=list,
    )
    insufficient_evidence: bool


class ClassificationModelResponse(BaseModel):
    classification: Classification
    summary: str
    fulfilled_conditions: list[ConditionEvidence] = Field(default_factory=list)
    unfulfilled_conditions: list[ConditionEvidence] = Field(default_factory=list)
    unknown_conditions: list[ConditionEvidence] = Field(default_factory=list)
    reasoning: str
    clarification_questions: list[ClarificationQuestion] = Field(
        default_factory=list,
    )
    insufficient_evidence: bool
