from sqlalchemy.orm import Session, selectinload

from app.models.kamus_term import KamusTerm
from app.models.literature_reference import LiteratureReference


def get_all_terms(
    db: Session,
    search: str | None = None,
    category: str | None = None
):
    query = db.query(KamusTerm).options(
        selectinload(KamusTerm.literature_references)
    )

    if search is not None and search.strip():
        search_pattern = f"%{search.strip()}%"
        query = query.filter(
            KamusTerm.name.ilike(search_pattern)
            | KamusTerm.minang_definition.ilike(search_pattern)
            | KamusTerm.indonesia_definition.ilike(search_pattern)
        )

    if category is not None:
        query = query.filter(KamusTerm.category == category)

    return query.order_by(KamusTerm.name.asc()).all()


def get_term_by_id(db: Session, term_id: int):
    return (
        db.query(KamusTerm)
        .options(selectinload(KamusTerm.literature_references))
        .filter(KamusTerm.id == term_id)
        .first()
    )


def get_all_references(db: Session):
    return db.query(LiteratureReference).order_by(
        LiteratureReference.reference_code.asc()
    ).all()
