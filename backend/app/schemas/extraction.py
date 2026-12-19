
from datetime import date, datetime
from typing import Optional, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator
)


# =====================================
# EXTRACTION DRAFT CREATE
# =====================================

class ExtractionDraftCreate(BaseModel):
    cerita: str = Field(min_length=10)


class AIExtractionRequest(BaseModel):
    cerita: str = Field(min_length=10)

    @field_validator("cerita")
    @classmethod
    def validate_cerita(cls, value):
        value = value.strip()
        if len(value) < 10:
            raise ValueError("Cerita minimal 10 karakter")
        return value


# =====================================
# EXTRACTION DRAFT UPDATE
# =====================================

class ExtractionDraftUpdate(BaseModel):
    hasil_ekstraksi: Optional[dict[str, Any]] = None
    status: Optional[str] = None

    @field_validator("status")
    @classmethod
    def validate_status(cls, value):
        if value is None:
            return value

        status_valid = {
            "menunggu_review",
            "disetujui",
            "ditolak"
        }

        value = value.strip().lower()

        if value not in status_valid:
            raise ValueError(
                "Status harus menunggu_review, disetujui, atau ditolak"
            )

        return value


# =====================================
# EXTRACTION DRAFT RESPONSE
# =====================================

class ExtractionDraftResponse(BaseModel):
    id: int
    cerita: str
    hasil_ekstraksi: Optional[dict[str, Any]] = None
    pemetaan_person: Optional[dict[str, Any]] = None
    status: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


# =====================================
# PERSON MATCH CANDIDATE
# =====================================

class PersonMatchCandidate(BaseModel):
    id: int
    nama: str
    jenis_kelamin: str
    tanggal_lahir: Optional[date] = None
    hubungan: Optional[str] = None


# =====================================
# PERSON MATCH ENTRY
# =====================================

class PersonMatchEntry(BaseModel):
    nama_ekstraksi: str
    jenis_kelamin_ekstraksi: Optional[str] = None
    hubungan_ekstraksi: Optional[str] = None
    status_pencocokan: Literal["ditemukan", "belum_ditemukan"]
    kandidat: list[PersonMatchCandidate]

    # Kandidat orang tua yang tidak tercantum
    # sebagai anggota dalam hasil ekstraksi.
    kandidat_ibu: list[PersonMatchCandidate] = Field(
        default_factory=list
    )
    kandidat_ayah: list[PersonMatchCandidate] = Field(
        default_factory=list
    )


class PersonMatchesResponse(BaseModel):
    draft_id: int
    total_anggota_keluarga: int
    hasil_pencocokan: list[PersonMatchEntry]


# =====================================
# EXTRACTED PERSON
# =====================================

class ExtractedPerson(BaseModel):
    nama: str = Field(min_length=2, max_length=150)
    jenis_kelamin: Optional[str] = None
    hubungan: Optional[str] = None
    ibu: Optional[str] = None
    ayah: Optional[str] = None
    evidence: Optional[Any] = None

    @field_validator("nama")
    @classmethod
    def validate_nama(cls, value):
        value = value.strip()

        if not value:
            raise ValueError(
                "Nama anggota keluarga tidak boleh kosong"
            )

        return value

    @field_validator("jenis_kelamin")
    @classmethod
    def validate_jenis_kelamin(cls, value):
        if value is None:
            return value

        value = value.strip().capitalize()

        if value not in ["Laki-laki", "Perempuan"]:
            raise ValueError(
                "Jenis kelamin harus Laki-laki atau Perempuan"
            )

        return value


# =====================================
# EXTRACTED ASSET
# =====================================

class ExtractedAsset(BaseModel):
    nama_aset: str = Field(min_length=2, max_length=150)
    jenis_aset: Optional[str] = Field(
        default=None,
        min_length=2,
        max_length=100
    )
    kategori: Optional[str] = None
    lokasi: Optional[str] = None
    deskripsi: Optional[str] = None
    pemilik: Optional[str] = None
    asal_usul: Optional[Any] = None
    pengelola: Optional[str] = None
    evidence: Optional[Any] = None

    @field_validator("nama_aset")
    @classmethod
    def validate_text(cls, value):
        value = value.strip()

        if not value:
            raise ValueError(
                "Nama aset dan jenis aset tidak boleh kosong"
            )

        return value


class ExtractedRelationship(BaseModel):
    person_1: str = Field(min_length=1, max_length=150)
    person_2: str = Field(min_length=1, max_length=150)
    relationship: str = Field(min_length=1, max_length=100)
    evidence: Optional[Any] = None

    @field_validator("person_1", "person_2", "relationship")
    @classmethod
    def validate_relationship_text(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Field relasi tidak boleh kosong")

        return value


# =====================================
# EXTRACTION RESULT
# =====================================

class ExtractionResult(BaseModel):
    keluarga: list[ExtractedPerson] = Field(
        default_factory=list
    )

    harta: list[ExtractedAsset] = Field(
        default_factory=list
    )

    summary: Optional[Any] = None

    relationships: list[ExtractedRelationship] = Field(
        default_factory=list
    )

    reported_facts: list[dict[str, Any]] = Field(
        default_factory=list
    )

    clarification_questions: list[Any] = Field(
        default_factory=list
    )

    uncertain_points: list[Any] = Field(
        default_factory=list
    )

    pusako_assessment: Optional[dict[str, Any]] = None
    ai_response: Optional[dict[str, Any]] = None


# =====================================
# PERSON MAPPING ITEM
# =====================================

class PersonMappingItem(BaseModel):
    aksi: Literal["gunakan_ada", "buat_baru"]

    person_id: Optional[int] = None
    jenis_kelamin: Optional[str] = None
    tanggal_lahir: Optional[date] = None
    hubungan: Optional[str] = None

    # Pilihan orang tua dari tabel persons.
    # Digunakan jika orang tua tidak tercantum
    # dalam hasil ekstraksi keluarga.
    ibu_person_id: Optional[int] = Field(
        default=None,
        gt=0
    )

    ayah_person_id: Optional[int] = Field(
        default=None,
        gt=0
    )

    @field_validator("jenis_kelamin")
    @classmethod
    def validate_mapping_gender(cls, value):
        if value is None:
            return value

        value = value.strip().capitalize()

        if value not in ["Laki-laki", "Perempuan"]:
            raise ValueError(
                "Jenis kelamin harus Laki-laki atau Perempuan"
            )

        return value

    @field_validator("person_id")
    @classmethod
    def validate_person_id(cls, value):
        if value is not None and value <= 0:
            raise ValueError(
                "Person ID harus lebih besar dari 0"
            )

        return value


# =====================================
# PERSON MAPPING REQUEST
# =====================================

class ExtractionPersonMappingUpdate(BaseModel):
    pemetaan_person: dict[str, PersonMappingItem] = Field(
        default_factory=dict
    )
