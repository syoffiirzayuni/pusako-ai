
from sqlalchemy import Column, Integer, Text, String, DateTime, JSON
from sqlalchemy.sql import func

from app.database import Base


class ExtractionDraft(Base):
    __tablename__ = "extraction_drafts"
    __table_args__ = {
        "mysql_engine": "InnoDB",
        "mysql_charset": "utf8mb4",
        "mysql_collate": "utf8mb4_unicode_ci"
    }

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    cerita = Column(
        Text,
        nullable=False
    )

    hasil_ekstraksi = Column(
        JSON,
        nullable=True
    )

    pemetaan_person = Column(
        JSON,
        nullable=True
    )

    status = Column(
        String(30),
        nullable=False,
        default="menunggu_review"
    )

    created_at = Column(
        DateTime,
        server_default=func.now()
    )

    updated_at = Column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now()
    )
