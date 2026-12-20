from sqlalchemy import Column, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class KamusTerm(Base):
    __tablename__ = "kamus_terms"
    __table_args__ = {
        "mysql_engine": "InnoDB",
        "mysql_charset": "utf8mb4",
        "mysql_collate": "utf8mb4_unicode_ci"
    }

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False, unique=True)
    category = Column(String(100), nullable=False)
    minang_definition = Column(Text, nullable=False)
    indonesia_definition = Column(Text, nullable=False)
    example = Column(Text, nullable=True)
    explanation = Column(Text, nullable=True)

    literature_references = relationship(
        "LiteratureReference",
        secondary="kamus_term_references",
        back_populates="kamus_terms"
    )
