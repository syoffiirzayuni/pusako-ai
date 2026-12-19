from sqlalchemy import Column, ForeignKey, Integer, UniqueConstraint

from app.database import Base


class KamusTermReference(Base):
    __tablename__ = "kamus_term_references"
    __table_args__ = (
        UniqueConstraint(
            "term_id",
            "reference_id",
            name="uq_kamus_term_reference"
        ),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci"
        }
    )

    id = Column(Integer, primary_key=True, index=True)
    term_id = Column(
        Integer,
        ForeignKey("kamus_terms.id", ondelete="CASCADE"),
        nullable=False
    )
    reference_id = Column(
        Integer,
        ForeignKey("literature_references.id", ondelete="CASCADE"),
        nullable=False
    )
