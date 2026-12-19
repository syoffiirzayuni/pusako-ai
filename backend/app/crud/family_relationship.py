from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.family_relationship import FamilyRelationship
from app.models.person import Person
from app.schemas.family_relationship import (
    FamilyRelationshipCreate,
    FamilyRelationshipUpdate
)


def get_all_family_relationships(db: Session):
    return db.query(FamilyRelationship).all()


def get_family_relationship_by_id(db: Session, relationship_id: int):
    return db.query(FamilyRelationship).filter(
        FamilyRelationship.id == relationship_id
    ).first()


def validate_person(db: Session, person_id: int):
    person = db.query(Person).filter(Person.id == person_id).first()
    if not person:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Anggota keluarga dengan ID {person_id} tidak ditemukan"
        )


def create_family_relationship(
    db: Session,
    relationship: FamilyRelationshipCreate
):
    if relationship.person_1_id == relationship.person_2_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Seseorang tidak dapat berhubungan dengan dirinya sendiri"
        )

    validate_person(db, relationship.person_1_id)
    validate_person(db, relationship.person_2_id)

    relationship_type = relationship.jenis_hubungan.strip().casefold()
    existing = db.query(FamilyRelationship).filter(
        FamilyRelationship.person_1_id == relationship.person_1_id,
        FamilyRelationship.person_2_id == relationship.person_2_id,
        FamilyRelationship.jenis_hubungan == relationship_type
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Relasi keluarga duplikat"
        )

    new_relationship = FamilyRelationship(
        person_1_id=relationship.person_1_id,
        person_2_id=relationship.person_2_id,
        jenis_hubungan=relationship_type,
        evidence=relationship.evidence,
        status_verifikasi="belum diverifikasi"
    )
    db.add(new_relationship)
    try:
        db.commit()
        db.refresh(new_relationship)
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Relasi keluarga duplikat atau melanggar batas database"
        ) from error
    except Exception:
        db.rollback()
        raise
    return new_relationship


def update_family_relationship(
    db: Session,
    relationship_id: int,
    relationship: FamilyRelationshipUpdate
):
    db_relationship = get_family_relationship_by_id(
        db, relationship_id
    )
    if not db_relationship:
        return None

    update_data = relationship.model_dump(exclude_unset=True)
    if "jenis_hubungan" in update_data:
        relationship_type = update_data["jenis_hubungan"].strip().casefold()
        duplicate = db.query(FamilyRelationship).filter(
            FamilyRelationship.id != relationship_id,
            FamilyRelationship.person_1_id
            == db_relationship.person_1_id,
            FamilyRelationship.person_2_id
            == db_relationship.person_2_id,
            FamilyRelationship.jenis_hubungan == relationship_type
        ).first()
        if duplicate:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Relasi keluarga duplikat"
            )
        update_data["jenis_hubungan"] = relationship_type

    for key, value in update_data.items():
        setattr(db_relationship, key, value)

    try:
        db.commit()
        db.refresh(db_relationship)
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Perubahan menghasilkan relasi keluarga duplikat"
        ) from error
    except Exception:
        db.rollback()
        raise
    return db_relationship


def delete_family_relationship(db: Session, relationship_id: int):
    db_relationship = get_family_relationship_by_id(
        db, relationship_id
    )
    if not db_relationship:
        return None

    db.delete(db_relationship)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    return db_relationship
