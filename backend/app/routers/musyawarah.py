
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.musyawarah import (
    MusyawarahCreate,
    MusyawarahUpdate,
    MusyawarahResponse
)
from app.crud import musyawarah as musyawarah_crud


router = APIRouter(
    prefix="/musyawarah",
    tags=["Musyawarah"]
)


@router.post(
    "/",
    response_model=MusyawarahResponse,
    status_code=status.HTTP_201_CREATED
)
def create_musyawarah(
    musyawarah: MusyawarahCreate,
    db: Session = Depends(get_db)
):
    return musyawarah_crud.create_musyawarah(
        db, musyawarah
    )


@router.get("/", response_model=list[MusyawarahResponse])
def get_all_musyawarah(
    story_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db)
):
    return musyawarah_crud.get_all_musyawarah(db, story_id=story_id)


@router.get("/{musyawarah_id}", response_model=MusyawarahResponse)
def get_musyawarah(
    musyawarah_id: int,
    db: Session = Depends(get_db)
):
    data = musyawarah_crud.get_musyawarah_by_id(
        db, musyawarah_id
    )

    if not data:
        raise HTTPException(
            status_code=404,
            detail="Data musyawarah tidak ditemukan"
        )

    return data


@router.put("/{musyawarah_id}", response_model=MusyawarahResponse)
def update_musyawarah(
    musyawarah_id: int,
    musyawarah: MusyawarahUpdate,
    db: Session = Depends(get_db)
):
    try:
        updated_data = musyawarah_crud.update_musyawarah(
            db, musyawarah_id, musyawarah
        )
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        )

    if not updated_data:
        raise HTTPException(
            status_code=404,
            detail="Data musyawarah tidak ditemukan"
        )

    return updated_data


@router.delete("/{musyawarah_id}")
def delete_musyawarah(
    musyawarah_id: int,
    db: Session = Depends(get_db)
):
    deleted_data = musyawarah_crud.delete_musyawarah(
        db, musyawarah_id
    )

    if not deleted_data:
        raise HTTPException(
            status_code=404,
            detail="Data musyawarah tidak ditemukan"
        )

    return {
        "success": True,
        "message": "Data musyawarah berhasil dihapus"
    }
