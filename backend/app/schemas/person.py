
from datetime import date
from typing import Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator
)


class PersonCreate(BaseModel):
    nama: str = Field(min_length=2, max_length=150)
    jenis_kelamin: str
    tanggal_lahir: Optional[date] = None
    ibu_id: Optional[int] = Field(default=None, gt=0)
    ayah_id: Optional[int] = Field(default=None, gt=0)
    hubungan: Optional[str] = Field(default=None, max_length=100)

    @field_validator("nama")
    @classmethod
    def validate_nama(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Nama tidak boleh kosong")

        return value

    @field_validator("jenis_kelamin")
    @classmethod
    def validate_jenis_kelamin(cls, value):
        cleaned = value.strip()
        if cleaned.casefold() == "tidak_diketahui":
            return "tidak_diketahui"

        normalized = cleaned.capitalize()

        if normalized not in ["Laki-laki", "Perempuan"]:
            raise ValueError(
                "Jenis kelamin harus Laki-laki, Perempuan, atau tidak_diketahui"
            )

        return normalized

    @field_validator("tanggal_lahir")
    @classmethod
    def validate_tanggal_lahir(cls, value):
        if value and value > date.today():
            raise ValueError("Tanggal lahir tidak boleh di masa depan")

        return value


class PersonUpdate(BaseModel):
    nama: Optional[str] = Field(default=None, min_length=2, max_length=150)
    jenis_kelamin: Optional[str] = None
    tanggal_lahir: Optional[date] = None
    ibu_id: Optional[int] = Field(default=None, gt=0)
    ayah_id: Optional[int] = Field(default=None, gt=0)
    hubungan: Optional[str] = Field(default=None, max_length=100)

    @field_validator("nama")
    @classmethod
    def validate_nama(cls, value):
        if value is None:
            return value

        value = value.strip()

        if not value:
            raise ValueError("Nama tidak boleh kosong")

        return value

    @field_validator("jenis_kelamin")
    @classmethod
    def validate_jenis_kelamin(cls, value):
        if value is None:
            return value

        cleaned = value.strip()
        if cleaned.casefold() == "tidak_diketahui":
            return "tidak_diketahui"

        normalized = cleaned.capitalize()

        if normalized not in ["Laki-laki", "Perempuan"]:
            raise ValueError(
                "Jenis kelamin harus Laki-laki, Perempuan, atau tidak_diketahui"
            )

        return normalized

    @field_validator("tanggal_lahir")
    @classmethod
    def validate_tanggal_lahir(cls, value):
        if value and value > date.today():
            raise ValueError("Tanggal lahir tidak boleh di masa depan")

        return value


class PersonResponse(PersonCreate):
    id: int

    model_config = ConfigDict(from_attributes=True)
