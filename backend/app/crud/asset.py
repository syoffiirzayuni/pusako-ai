
from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.person import Person
from app.schemas.asset import AssetCreate, AssetUpdate
from app.services.story_session import get_story_session


def get_all_assets(
    db: Session,
    sumber_informasi: str | None = None,
    story_id: int | None = None,
):
    query = db.query(Asset)
    if story_id is not None:
        asset_ids = get_story_session(db, story_id)["asset_ids"]
        if not asset_ids:
            return []
        query = query.filter(Asset.id.in_(asset_ids))
    if sumber_informasi is not None:
        query = query.filter(Asset.sumber_informasi == sumber_informasi)
    return query.order_by(Asset.id.desc()).all()


def get_asset_by_id(db: Session, asset_id: int):
    return db.query(Asset).filter(
        Asset.id == asset_id
    ).first()


def validate_person_reference(
    db: Session,
    person_id: int | None,
    field_name: str
):
    if person_id is None:
        return

    person = db.query(Person).filter(
        Person.id == person_id
    ).first()

    if not person:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"{field_name} dengan ID {person_id} "
                "tidak ditemukan"
            )
        )


def create_asset(db: Session, asset: AssetCreate):
    validate_person_reference(
        db,
        asset.pemilik_id,
        "Pemilik aset"
    )

    validate_person_reference(
        db,
        asset.pengelola_id,
        "Pengelola aset"
    )

    new_asset = Asset(**asset.model_dump())

    try:
        db.add(new_asset)
        db.commit()
        db.refresh(new_asset)

        return new_asset

    except IntegrityError as error:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Data aset melanggar batasan "
                "integritas database"
            )
        ) from error

    except Exception:
        db.rollback()
        raise


def update_asset(
    db: Session,
    asset_id: int,
    asset: AssetUpdate
):
    db_asset = get_asset_by_id(db, asset_id)

    if not db_asset:
        return None

    update_data = asset.model_dump(
        exclude_unset=True
    )

    if "pemilik_id" in update_data:
        validate_person_reference(
            db,
            update_data["pemilik_id"],
            "Pemilik aset"
        )

    if "pengelola_id" in update_data:
        validate_person_reference(
            db,
            update_data["pengelola_id"],
            "Pengelola aset"
        )

    try:
        for key, value in update_data.items():
            setattr(db_asset, key, value)

        db.commit()
        db.refresh(db_asset)

        return db_asset

    except IntegrityError as error:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Perubahan aset melanggar batasan "
                "integritas database"
            )
        ) from error

    except Exception:
        db.rollback()
        raise


def delete_asset(db: Session, asset_id: int):
    db_asset = get_asset_by_id(db, asset_id)

    if not db_asset:
        return None

    try:
        db.delete(db_asset)
        db.commit()

        return db_asset

    except IntegrityError as error:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Aset tidak dapat dihapus karena "
                "masih memiliki keterkaitan dengan data lain"
            )
        ) from error

    except Exception:
        db.rollback()
        raise
