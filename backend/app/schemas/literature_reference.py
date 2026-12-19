from typing import Optional

from pydantic import BaseModel, ConfigDict


class LiteratureReferenceResponse(BaseModel):
    id: int
    reference_code: str
    title: str
    source_detail: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
