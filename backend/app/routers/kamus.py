from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.crud import kamus as kamus_crud
from app.database import get_db
from app.schemas.kamus import KamusTermResponse
from app.schemas.literature_reference import LiteratureReferenceResponse


router = APIRouter(
    prefix="/kamus",
    tags=["Kamus Adat"]
)

references_router = APIRouter(
    tags=["Kamus Adat"]
)


@router.get(
    "",
    response_model=list[KamusTermResponse]
)
def get_all_terms(
    search: str | None = None,
    category: str | None = None,
    db: Session = Depends(get_db)
):
    return kamus_crud.get_all_terms(
        db,
        search=search,
        category=category
    )


@router.get(
    "/{term_id}",
    response_model=KamusTermResponse
)
def get_term(
    term_id: int,
    db: Session = Depends(get_db)
):
    term = kamus_crud.get_term_by_id(db, term_id)
    if term is None:
        raise HTTPException(
            status_code=404,
            detail="Istilah adat tidak ditemukan"
        )
    return term


@references_router.get(
    "/references",
    response_model=list[LiteratureReferenceResponse]
)
def get_all_references(db: Session = Depends(get_db)):
    return kamus_crud.get_all_references(db)
