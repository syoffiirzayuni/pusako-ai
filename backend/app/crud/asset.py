
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.asset import Asset
from app.models.person import Person
from app.schemas.asset import AssetCreate, AssetUpdate


def get_all_assets(db: Session):
    return db.query(Asset).all()


def get_asset_by_id(db: Session, asset_id: int):
    return db.query(Asset).filter(Asset.id == asset_id).first()


def validate_person_reference(
    db: Session,
    person_id: int | None,
    field_name: str
):
    if person_id is None:
        return

    owner = db.query(Person).filter(
        Person.id == person_id
    ).first()

    if not owner:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{field_name} dengan ID {person_id} tidak ditemukan"
        )


def create_asset(db: Session, asset: AssetCreate):
    validate_person_reference(
        db, asset.pemilik_id, "Pemilik aset"
    )
    validate_person_reference(
        db, asset.pengelola_id, "Pengelola aset"
    )

    new_asset = Asset(**asset.model_dump())

    db.add(new_asset)
    db.commit()
    db.refresh(new_asset)

    return new_asset


def update_asset(db: Session, asset_id: int, asset: AssetUpdate):
    db_asset = get_asset_by_id(db, asset_id)

    if not db_asset:
        return None

    update_data = asset.model_dump(exclude_unset=True)

    if "pemilik_id" in update_data:
        validate_person_reference(
            db, update_data["pemilik_id"], "Pemilik aset"
        )
    if "pengelola_id" in update_data:
        validate_person_reference(
            db, update_data["pengelola_id"], "Pengelola aset"
        )

    for key, value in update_data.items():
        setattr(db_asset, key, value)

    db.commit()
    db.refresh(db_asset)

    return db_asset


def delete_asset(db: Session, asset_id: int):
    db_asset = get_asset_by_id(db, asset_id)

    if not db_asset:
        return None

    db.delete(db_asset)
    db.commit()

    return db_asset
