
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, field_validator


class AssetCreate(BaseModel):
    nama_aset: str
    jenis_aset: str
    kategori: Optional[str] = None
    lokasi: Optional[str] = None
    deskripsi: Optional[str] = None
    pemilik_id: Optional[int] = None
    pengelola_id: Optional[int] = None
    asal_usul: Optional[str] = None
    sumber_informasi: Optional[str] = None

    @field_validator("kategori")
    @classmethod
    def validate_kategori(cls, value):
        if value is None:
            return value

        kategori_valid = {
            "pusako tinggi": "Pusako Tinggi",
            "pusako rendah": "Pusako Rendah",
            "belum diklasifikasikan": "Belum Diklasifikasikan"
        }

        value = value.strip().lower()

        if value not in kategori_valid:
            raise ValueError(
                "Kategori harus Pusako Tinggi, Pusako Rendah, "
                "atau Belum Diklasifikasikan"
            )

        return kategori_valid[value]


class AssetUpdate(BaseModel):
    nama_aset: Optional[str] = None
    jenis_aset: Optional[str] = None
    kategori: Optional[str] = None
    lokasi: Optional[str] = None
    deskripsi: Optional[str] = None
    pemilik_id: Optional[int] = None
    pengelola_id: Optional[int] = None
    asal_usul: Optional[str] = None
    sumber_informasi: Optional[str] = None
    status: Optional[str] = None

    @field_validator("kategori")
    @classmethod
    def validate_kategori(cls, value):
        if value is None:
            return value

        kategori_valid = {
            "pusako tinggi": "Pusako Tinggi",
            "pusako rendah": "Pusako Rendah",
            "belum diklasifikasikan": "Belum Diklasifikasikan"
        }

        value = value.strip().lower()

        if value not in kategori_valid:
            raise ValueError(
                "Kategori harus Pusako Tinggi, Pusako Rendah, "
                "atau Belum Diklasifikasikan"
            )

        return kategori_valid[value]

    @field_validator("status")
    @classmethod
    def validate_status(cls, value):
        if value is None:
            return value

        status_valid = {
            "belum diverifikasi",
            "terverifikasi",
            "ditolak"
        }

        value = value.strip().lower()

        if value not in status_valid:
            raise ValueError(
                "Status harus Belum Diverifikasi, "
                "Terverifikasi, atau Ditolak"
            )

        return value


class AssetResponse(AssetCreate):
    id: int
    status: str
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
