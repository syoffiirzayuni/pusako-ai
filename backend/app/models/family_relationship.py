from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class FamilyRelationship(Base):
    __tablename__ = "family_relationships"
    __table_args__ = (
        UniqueConstraint(
            "person_1_id",
            "person_2_id",
            "jenis_hubungan",
            name="uq_family_relationship"
        ),
        CheckConstraint(
            "person_1_id != person_2_id",
            name="ck_family_relationship_distinct"
        ),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci"
        }
    )

    id = Column(Integer, primary_key=True, index=True)
    person_1_id = Column(
        Integer,
        ForeignKey("persons.id"),
        nullable=False
    )
    person_2_id = Column(
        Integer,
        ForeignKey("persons.id"),
        nullable=False
    )
    jenis_hubungan = Column(String(100), nullable=False)
    evidence = Column(Text, nullable=True)
    status_verifikasi = Column(
        String(50),
        nullable=False,
        default="belum diverifikasi",
        server_default="belum diverifikasi"
    )
    created_at = Column(DateTime, server_default=func.now())

    person_1 = relationship(
        "Person",
        foreign_keys=[person_1_id]
    )
    person_2 = relationship(
        "Person",
        foreign_keys=[person_2_id]
    )
