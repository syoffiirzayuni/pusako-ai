from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

RELATIONSHIP_STATUSES = {
    "belum diverifikasi",
    "terverifikasi",
    "ditolak"
}


class FamilyRelationshipCreate(BaseModel):
    person_1_id: int = Field(
        gt=0,
        description="Subject: pihak yang dijelaskan oleh jenis_hubungan."
    )
    person_2_id: int = Field(
        gt=0,
        description="Target relasi dari person_1_id."
    )
    jenis_hubungan: str = Field(min_length=2, max_length=100)
    evidence: Optional[str] = None

    @field_validator("jenis_hubungan")
    @classmethod
    def validate_type(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Jenis hubungan tidak boleh kosong")
        return value


class FamilyRelationshipUpdate(BaseModel):
    jenis_hubungan: Optional[str] = Field(
        default=None,
        min_length=2,
        max_length=100
    )
    evidence: Optional[str] = None
    status_verifikasi: Optional[str] = None

    @field_validator("jenis_hubungan")
    @classmethod
    def validate_type(cls, value):
        if value is None:
            raise ValueError("Jenis hubungan tidak boleh kosong")
        value = value.strip()
        if not value:
            raise ValueError("Jenis hubungan tidak boleh kosong")
        return value

    @field_validator("status_verifikasi")
    @classmethod
    def validate_status(cls, value):
        if value is None:
            raise ValueError("Status verifikasi relasi tidak boleh null")
        value = value.strip().lower()
        if value not in RELATIONSHIP_STATUSES:
            raise ValueError("Status verifikasi relasi tidak valid")
        return value


class FamilyRelationshipResponse(FamilyRelationshipCreate):
    id: int
    status_verifikasi: str
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
