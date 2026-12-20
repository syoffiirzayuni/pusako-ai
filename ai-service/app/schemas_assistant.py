from pydantic import BaseModel, Field, field_validator


class AssistantRequest(BaseModel):
    question: str = Field(
        min_length=3,
        max_length=4000,
        description="Pertanyaan pengguna mengenai adat dan harto pusako",
    )

    @field_validator("question")
    @classmethod
    def question_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Pertanyaan tidak boleh kosong.")
        return value


class AssistantModelResponse(BaseModel):
    answer: str = Field(description="Jawaban literasi berdasarkan konteks")
    needs_clarification: bool = Field(
        default=False,
        description="Apakah pertanyaan pengguna perlu diperjelas",
    )
    clarifying_questions: list[str] = Field(default_factory=list)
    insufficient_context: bool = Field(
        default=False,
        description="Apakah referensi yang ditemukan belum cukup",
    )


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
