
from sqlalchemy import Column, Integer, String, Text, DateTime
from sqlalchemy.sql import func
from app.database import Base


class Musyawarah(Base):
    __tablename__ = "musyawarah"

    id = Column(Integer, primary_key=True, index=True)
    judul = Column(String(200), nullable=False)
    deskripsi = Column(Text, nullable=True)

    status = Column(
        String(50),
        nullable=False,
        default="draft"
    )

    hasil = Column(Text, nullable=True)

    created_at = Column(
        DateTime,
        server_default=func.now()
    )
