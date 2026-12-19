
from sqlalchemy import Column, Integer, String, Date, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class Person(Base):
    __tablename__ = "persons"
    __table_args__ = {
        "mysql_engine": "InnoDB",
        "mysql_charset": "utf8mb4",
        "mysql_collate": "utf8mb4_unicode_ci"
    }

    id = Column(Integer, primary_key=True, index=True)
    nama = Column(String(150), nullable=False)
    jenis_kelamin = Column(String(20), nullable=False)
    tanggal_lahir = Column(Date, nullable=True)

    ibu_id = Column(Integer, ForeignKey("persons.id"), nullable=True)
    ayah_id = Column(Integer, ForeignKey("persons.id"), nullable=True)

    hubungan = Column(String(100), nullable=True)

    ibu = relationship(
        "Person",
        remote_side="Person.id",
        foreign_keys=[ibu_id],
        backref="anak_dari_ibu"
    )

    ayah = relationship(
        "Person",
        remote_side="Person.id",
        foreign_keys=[ayah_id],
        backref="anak_dari_ayah"
    )
