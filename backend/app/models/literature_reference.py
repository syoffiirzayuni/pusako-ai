from sqlalchemy import Column, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class LiteratureReference(Base):
    __tablename__ = "literature_references"
    __table_args__ = {
        "mysql_engine": "InnoDB",
        "mysql_charset": "utf8mb4",
        "mysql_collate": "utf8mb4_unicode_ci"
    }

    id = Column(Integer, primary_key=True, index=True)
    reference_code = Column(String(10), nullable=False, unique=True)
    title = Column(String(255), nullable=False)
    source_detail = Column(Text, nullable=True)

    kamus_terms = relationship(
        "KamusTerm",
        secondary="kamus_term_references",
        back_populates="literature_references"
    )
