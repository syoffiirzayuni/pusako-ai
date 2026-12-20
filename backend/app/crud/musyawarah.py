
from sqlalchemy.orm import Session

from app.models.musyawarah import Musyawarah
from app.schemas.musyawarah import MusyawarahCreate, MusyawarahUpdate
from app.services.story_session import musyawarah_matches_story


def get_all_musyawarah(db: Session, story_id: int | None = None):
    rows = (
        db.query(Musyawarah)
        .order_by(Musyawarah.id.desc())
        .all()
    )
    if story_id is not None:
        return [row for row in rows if musyawarah_matches_story(row, story_id)]
    return rows


def get_musyawarah_by_id(db: Session, musyawarah_id: int):
    return (
        db.query(Musyawarah)
        .filter(Musyawarah.id == musyawarah_id)
        .first()
    )


def create_musyawarah(
    db: Session,
    musyawarah: MusyawarahCreate
):
    new_musyawarah = Musyawarah(
        **musyawarah.model_dump()
    )

    try:
        db.add(new_musyawarah)
        db.commit()
        db.refresh(new_musyawarah)
        return new_musyawarah
    except Exception:
        db.rollback()
        raise


def update_musyawarah(
    db: Session,
    musyawarah_id: int,
    musyawarah: MusyawarahUpdate
):
    db_musyawarah = get_musyawarah_by_id(
        db, musyawarah_id
    )

    if not db_musyawarah:
        return None

    update_data = musyawarah.model_dump(
        exclude_unset=True
    )

    status_baru = update_data.get(
        "status", db_musyawarah.status
    )

    hasil_baru = update_data.get(
        "hasil", db_musyawarah.hasil
    )

    if status_baru == "selesai" and not (
        hasil_baru and hasil_baru.strip()
    ):
        raise ValueError(
            "Hasil musyawarah wajib diisi jika status selesai"
        )

    try:
        for key, value in update_data.items():
            setattr(db_musyawarah, key, value)

        db.commit()
        db.refresh(db_musyawarah)
        return db_musyawarah
    except Exception:
        db.rollback()
        raise


def delete_musyawarah(
    db: Session,
    musyawarah_id: int
):
    db_musyawarah = get_musyawarah_by_id(
        db, musyawarah_id
    )

    if not db_musyawarah:
        return None

    try:
        db.delete(db_musyawarah)
        db.commit()
        return db_musyawarah
    except Exception:
        db.rollback()
        raise
