
from pydantic import BaseModel, ConfigDict
from typing import Optional


class MusyawarahCreate(BaseModel):
    judul: str
    deskripsi: Optional[str] = None
    status: Optional[str] = "draft"
    hasil: Optional[str] = None


class MusyawarahUpdate(BaseModel):
    judul: Optional[str] = None
    deskripsi: Optional[str] = None
    status: Optional[str] = None
    hasil: Optional[str] = None


class MusyawarahResponse(MusyawarahCreate):
    id: int

    model_config = ConfigDict(from_attributes=True)
