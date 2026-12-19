
from sqlalchemy.orm import Session
from app.models.musyawarah import Musyawarah
from app.schemas.musyawarah import MusyawarahCreate, MusyawarahUpdate


def get_all_musyawarah(db: Session):
    return db.query(Musyawarah).order_by(Musyawarah.id.desc()).all()


def get_musyawarah_by_id(db: Session, musyawarah_id: int):
    return db.query(Musyawarah).filter(
        Musyawarah.id == musyawarah_id
    ).first()


def create_musyawarah(db: Session, musyawarah: MusyawarahCreate):
    new_musyawarah = Musyawarah(**musyawarah.model_dump())
    db.add(new_musyawarah)
    db.commit()
    db.refresh(new_musyawarah)
    return new_musyawarah


def update_musyawarah(
    db: Session,
    musyawarah_id: int,
    musyawarah: MusyawarahUpdate
):
    db_musyawarah = get_musyawarah_by_id(db, musyawarah_id)

    if not db_musyawarah:
        return None

    update_data = musyawarah.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(db_musyawarah, key, value)

    db.commit()
    db.refresh(db_musyawarah)
    return db_musyawarah


def delete_musyawarah(db: Session, musyawarah_id: int):
    db_musyawarah = get_musyawarah_by_id(db, musyawarah_id)

    if not db_musyawarah:
        return None

    db.delete(db_musyawarah)
    db.commit()
    return db_musyawarah
