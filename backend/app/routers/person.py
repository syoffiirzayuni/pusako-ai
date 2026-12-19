
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.person import PersonCreate, PersonUpdate, PersonResponse
from app.crud import person as person_crud


router = APIRouter(
    prefix="/persons",
    tags=["Persons"]
)


@router.post("/", response_model=PersonResponse, status_code=status.HTTP_201_CREATED)
def create_person(
    person: PersonCreate,
    db: Session = Depends(get_db)
):
    return person_crud.create_person(db, person)


@router.get("/", response_model=list[PersonResponse])
def get_all_persons(db: Session = Depends(get_db)):
    return person_crud.get_all_persons(db)


@router.get("/{person_id}", response_model=PersonResponse)
def get_person(person_id: int, db: Session = Depends(get_db)):
    person = person_crud.get_person_by_id(db, person_id)

    if not person:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data anggota keluarga tidak ditemukan"
        )

    return person


@router.put("/{person_id}", response_model=PersonResponse)
def update_person(
    person_id: int,
    person: PersonUpdate,
    db: Session = Depends(get_db)
):
    updated_person = person_crud.update_person(db, person_id, person)

    if not updated_person:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data anggota keluarga tidak ditemukan"
        )

    return updated_person


@router.delete("/{person_id}")
def delete_person(person_id: int, db: Session = Depends(get_db)):
    deleted_person = person_crud.delete_person(db, person_id)

    if not deleted_person:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data anggota keluarga tidak ditemukan"
        )

    return {
        "success": True,
        "message": "Data anggota keluarga berhasil dihapus"
    }
