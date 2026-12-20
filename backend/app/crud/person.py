
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.person import Person
from app.models.asset import Asset
from app.models.family_relationship import FamilyRelationship
from app.schemas.person import PersonCreate, PersonUpdate
from app.services.story_session import get_story_session


def get_all_persons(db: Session, story_id: int | None = None):
    query = db.query(Person)
    if story_id is not None:
        person_ids = get_story_session(db, story_id)["person_ids"]
        if not person_ids:
            return []
        query = query.filter(Person.id.in_(person_ids))
    return query.all()


def get_person_by_id(db: Session, person_id: int):
    return db.query(Person).filter(Person.id == person_id).first()


def validate_parent(
    db: Session,
    parent_id: int | None,
    expected_gender: str,
    parent_type: str,
    person_id: int | None = None
):
    if parent_id is None:
        return

    if person_id is not None and parent_id == person_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Seseorang tidak boleh menjadi orang tua bagi dirinya sendiri"
        )

    parent = get_person_by_id(db, parent_id)

    if not parent:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Anggota keluarga dengan ID {parent_id} tidak ditemukan"
        )

    if parent.jenis_kelamin != expected_gender:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Data {parent_type} harus berjenis kelamin {expected_gender}"
        )


def creates_cycle(
    db: Session,
    person_id: int,
    ibu_id: int | None,
    ayah_id: int | None,
    parent_map: dict[int, list[int | None]] | None = None,
):
    if parent_map is None:
        parent_map = {
            person.id: [person.ibu_id, person.ayah_id]
            for person in db.query(Person).all()
        }

    stack = [ibu_id, ayah_id]
    visited = set()

    while stack:
        current_id = stack.pop()

        if current_id is None:
            continue

        if current_id == person_id:
            return True

        if current_id in visited:
            continue

        visited.add(current_id)

        stack.extend(parent_map.get(current_id, []))

    return False


def create_person(db: Session, person: PersonCreate):
    validate_parent(
        db, person.ibu_id, "Perempuan", "ibu"
    )

    validate_parent(
        db, person.ayah_id, "Laki-laki", "ayah"
    )

    new_person = Person(**person.model_dump())

    db.add(new_person)
    db.commit()
    db.refresh(new_person)

    return new_person


def update_person(db: Session, person_id: int, person: PersonUpdate):
    db_person = get_person_by_id(db, person_id)

    if not db_person:
        return None

    update_data = person.model_dump(exclude_unset=True)

    new_ibu_id = update_data.get("ibu_id", db_person.ibu_id)
    new_ayah_id = update_data.get("ayah_id", db_person.ayah_id)

    validate_parent(
        db, new_ibu_id, "Perempuan", "ibu", person_id
    )

    validate_parent(
        db, new_ayah_id, "Laki-laki", "ayah", person_id
    )

    if creates_cycle(db, person_id, new_ibu_id, new_ayah_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Perubahan ini menyebabkan siklus dalam silsilah keluarga"
        )

    for key, value in update_data.items():
        setattr(db_person, key, value)

    db.commit()
    db.refresh(db_person)

    return db_person


def delete_person(db: Session, person_id: int):
    db_person = get_person_by_id(db, person_id)

    if not db_person:
        return None

    has_children = db.query(Person).filter(
        (Person.ibu_id == person_id) |
        (Person.ayah_id == person_id)
    ).first()

    if has_children:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Anggota keluarga tidak dapat dihapus karena masih memiliki anak yang terhubung"
        )

    has_family_relationship = db.query(FamilyRelationship).filter(
        (FamilyRelationship.person_1_id == person_id) |
        (FamilyRelationship.person_2_id == person_id)
    ).first()
    if has_family_relationship:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Anggota keluarga tidak dapat dihapus karena masih "
                "memiliki relasi keluarga yang terhubung"
            )
        )

    has_asset_reference = db.query(Asset).filter(
        (Asset.pemilik_id == person_id) |
        (Asset.pengelola_id == person_id)
    ).first()
    if has_asset_reference:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Anggota keluarga tidak dapat dihapus karena masih "
                "terhubung dengan data aset"
            )
        )

    db.delete(db_person)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    return db_person
