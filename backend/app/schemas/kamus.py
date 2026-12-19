from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.literature_reference import LiteratureReferenceResponse


class KamusTermResponse(BaseModel):
    id: int
    name: str
    category: str
    minang_definition: str
    indonesia_definition: str
    example: Optional[str] = None
    explanation: Optional[str] = None
    literature_references: list[LiteratureReferenceResponse] = Field(
        default_factory=list
    )

    model_config = ConfigDict(from_attributes=True)
