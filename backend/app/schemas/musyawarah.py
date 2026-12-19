
from typing import Optional, Literal

from pydantic import BaseModel, ConfigDict, model_validator


StatusMusyawarah = Literal["draft", "berlangsung", "selesai"]


class MusyawarahCreate(BaseModel):
    judul: str
    deskripsi: Optional[str] = None
    status: StatusMusyawarah = "draft"
    hasil: Optional[str] = None

    @model_validator(mode="after")
    def validate_hasil_selesai(self):
        if self.status == "selesai" and not (
            self.hasil and self.hasil.strip()
        ):
            raise ValueError(
                "Hasil musyawarah wajib diisi jika status selesai"
            )
        return self


class MusyawarahUpdate(BaseModel):
    judul: Optional[str] = None
    deskripsi: Optional[str] = None
    status: Optional[StatusMusyawarah] = None
    hasil: Optional[str] = None


class MusyawarahResponse(BaseModel):
    id: int
    judul: str
    deskripsi: Optional[str] = None
    status: StatusMusyawarah
    hasil: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
