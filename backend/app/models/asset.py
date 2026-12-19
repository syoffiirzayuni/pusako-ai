
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.database import Base


class Asset(Base):
    __tablename__ = "assets"

    id = Column(Integer, primary_key=True, index=True)

    nama_aset = Column(String(150), nullable=False)
    jenis_aset = Column(String(100), nullable=False)
    kategori = Column(String(100), nullable=True)

    lokasi = Column(String(255), nullable=True)
    deskripsi = Column(Text, nullable=True)

    pemilik_id = Column(
        Integer,
        ForeignKey("persons.id"),
        nullable=True
    )

    status = Column(
        String(50),
        nullable=False,
        default="belum diverifikasi"
    )

    sumber_informasi = Column(String(150), nullable=True)

    created_at = Column(
        DateTime,
        server_default=func.now()
    )

    pemilik = relationship("Person", foreign_keys=[pemilik_id])
