
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.asset import AssetCreate, AssetUpdate, AssetResponse
from app.crud import asset as asset_crud
from app.services.story_session import append_story_asset_id


router = APIRouter(
    prefix="/assets",
    tags=["Harato"]
)


@router.post(
    "/",
    response_model=AssetResponse,
    status_code=status.HTTP_201_CREATED
)
def create_asset(
    asset: AssetCreate,
    story_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db)
):
    created = asset_crud.create_asset(db, asset)
    if story_id is not None:
        append_story_asset_id(db, story_id, created.id)
    return created


@router.get("/", response_model=list[AssetResponse])
def get_all_assets(
    source: Optional[str] = Query(default=None),
    story_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db)
):
    return asset_crud.get_all_assets(
        db,
        sumber_informasi=source,
        story_id=story_id,
    )


@router.get("/{asset_id}", response_model=AssetResponse)
def get_asset(
    asset_id: int,
    db: Session = Depends(get_db)
):
    asset = asset_crud.get_asset_by_id(db, asset_id)

    if not asset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data harta tidak ditemukan"
        )

    return asset


@router.put("/{asset_id}", response_model=AssetResponse)
def update_asset(
    asset_id: int,
    asset: AssetUpdate,
    db: Session = Depends(get_db)
):
    updated_asset = asset_crud.update_asset(
        db, asset_id, asset
    )

    if not updated_asset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data harta tidak ditemukan"
        )

    return updated_asset


@router.delete("/{asset_id}")
def delete_asset(
    asset_id: int,
    db: Session = Depends(get_db)
):
    deleted_asset = asset_crud.delete_asset(db, asset_id)

    if not deleted_asset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data harta tidak ditemukan"
        )

    return {
        "success": True,
        "message": "Data harta berhasil dihapus"
    }
