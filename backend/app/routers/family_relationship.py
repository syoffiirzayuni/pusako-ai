from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.crud import family_relationship as relationship_crud
from app.schemas.family_relationship import (
    FamilyRelationshipCreate,
    FamilyRelationshipResponse,
    FamilyRelationshipUpdate
)


router = APIRouter(
    prefix="/family-relationships",
    tags=["Family Relationship"]
)


@router.get("/", response_model=list[FamilyRelationshipResponse])
def get_all(
    story_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db)
):
    return relationship_crud.get_all_family_relationships(db, story_id=story_id)


@router.get(
    "/{relationship_id}",
    response_model=FamilyRelationshipResponse
)
def get_one(
    relationship_id: int,
    db: Session = Depends(get_db)
):
    relationship = relationship_crud.get_family_relationship_by_id(
        db, relationship_id
    )
    if not relationship:
        raise HTTPException(
            status_code=404,
            detail="Relasi keluarga tidak ditemukan"
        )
    return relationship


@router.post(
    "/",
    response_model=FamilyRelationshipResponse,
    status_code=status.HTTP_201_CREATED
)
def create(
    relationship: FamilyRelationshipCreate,
    db: Session = Depends(get_db)
):
    return relationship_crud.create_family_relationship(
        db, relationship
    )


@router.put(
    "/{relationship_id}",
    response_model=FamilyRelationshipResponse
)
def update(
    relationship_id: int,
    relationship: FamilyRelationshipUpdate,
    db: Session = Depends(get_db)
):
    updated = relationship_crud.update_family_relationship(
        db, relationship_id, relationship
    )
    if not updated:
        raise HTTPException(
            status_code=404,
            detail="Relasi keluarga tidak ditemukan"
        )
    return updated


@router.delete("/{relationship_id}")
def delete(
    relationship_id: int,
    db: Session = Depends(get_db)
):
    deleted = relationship_crud.delete_family_relationship(
        db, relationship_id
    )
    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Relasi keluarga tidak ditemukan"
        )
    return {
        "success": True,
        "message": "Relasi keluarga berhasil dihapus"
    }
