
from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.family_relationship import FamilyRelationship
from app.models.person import Person
from app.schemas.family_relationship import (
    FamilyRelationshipCreate,
    FamilyRelationshipUpdate
)
from app.services.story_session import get_story_session


def get_all_family_relationships(db: Session, story_id: int | None = None):
    query = db.query(FamilyRelationship)
    if story_id is not None:
        session_meta = get_story_session(db, story_id)
        rel_ids = session_meta["relationship_ids"]
        person_ids = session_meta["person_ids"]
        if not rel_ids and not person_ids:
            return []
        if rel_ids:
            query = query.filter(FamilyRelationship.id.in_(rel_ids))
        else:
            query = query.filter(
                FamilyRelationship.person_1_id.in_(person_ids)
                & FamilyRelationship.person_2_id.in_(person_ids)
            )
    return query.all()


def get_family_relationship_by_id(
    db: Session,
    relationship_id: int
):
    return db.query(FamilyRelationship).filter(
        FamilyRelationship.id == relationship_id
    ).first()


def validate_person(db: Session, person_id: int):
    person = db.query(Person).filter(
        Person.id == person_id
    ).first()

    if not person:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Anggota keluarga dengan ID {person_id} "
                "tidak ditemukan"
            )
        )

    return person


def validate_distinct_persons(person_1_id: int, person_2_id: int):
    if person_1_id == person_2_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Seseorang tidak dapat berhubungan "
                "dengan dirinya sendiri"
            )
        )


def normalize_relationship_type(value: str):
    normalized = value.strip().casefold()

    if not normalized:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Jenis hubungan tidak boleh kosong"
        )

    return normalized


def find_duplicate_relationship(
    db: Session,
    person_1_id: int,
    person_2_id: int,
    relationship_type: str,
    exclude_id: int | None = None
):
    query = db.query(FamilyRelationship).filter(
        FamilyRelationship.person_1_id == person_1_id,
        FamilyRelationship.person_2_id == person_2_id,
        FamilyRelationship.jenis_hubungan == relationship_type
    )

    if exclude_id is not None:
        query = query.filter(
            FamilyRelationship.id != exclude_id
        )

    return query.first()


def create_family_relationship(
    db: Session,
    relationship: FamilyRelationshipCreate
):
    validate_distinct_persons(
        relationship.person_1_id,
        relationship.person_2_id
    )

    validate_person(db, relationship.person_1_id)
    validate_person(db, relationship.person_2_id)

    relationship_type = normalize_relationship_type(
        relationship.jenis_hubungan
    )

    duplicate = find_duplicate_relationship(
        db,
        relationship.person_1_id,
        relationship.person_2_id,
        relationship_type
    )

    if duplicate:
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

    try:
        db.add(new_relationship)
        db.commit()
        db.refresh(new_relationship)

        return new_relationship

    except IntegrityError as error:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Relasi keluarga duplikat atau "
                "melanggar batas database"
            )
        ) from error

    except Exception:
        db.rollback()
        raise


def update_family_relationship(
    db: Session,
    relationship_id: int,
    relationship: FamilyRelationshipUpdate
):
    db_relationship = get_family_relationship_by_id(
        db,
        relationship_id
    )

    if not db_relationship:
        return None

    update_data = relationship.model_dump(
        exclude_unset=True
    )

    # Menentukan jenis hubungan yang akan digunakan.
    new_relationship_type = update_data.get(
        "jenis_hubungan",
        db_relationship.jenis_hubungan
    )

    if new_relationship_type is not None:
        new_relationship_type = normalize_relationship_type(
            new_relationship_type
        )

    # Memeriksa duplikasi menggunakan seluruh kombinasi data.
    duplicate = find_duplicate_relationship(
        db,
        db_relationship.person_1_id,
        db_relationship.person_2_id,
        new_relationship_type,
        exclude_id=relationship_id
    )

    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Relasi keluarga duplikat"
        )

    if "jenis_hubungan" in update_data:
        update_data["jenis_hubungan"] = new_relationship_type

    try:
        for key, value in update_data.items():
            setattr(db_relationship, key, value)

        db.commit()
        db.refresh(db_relationship)

        return db_relationship

    except IntegrityError as error:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Perubahan menghasilkan relasi keluarga "
                "duplikat atau melanggar batas database"
            )
        ) from error

    except Exception:
        db.rollback()
        raise


def delete_family_relationship(
    db: Session,
    relationship_id: int
):
    db_relationship = get_family_relationship_by_id(
        db,
        relationship_id
    )

    if not db_relationship:
        return None

    try:
        db.delete(db_relationship)
        db.commit()

        return db_relationship

    except Exception:
        db.rollback()
        raise
