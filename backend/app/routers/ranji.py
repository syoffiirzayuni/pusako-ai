
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.crud.ranji import get_ranji_tree


router = APIRouter(
    prefix="/ranji",
    tags=["Ranji"]
)


@router.get("/tree")
def get_tree(
    story_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db)
):
    return {
        "success": True,
        "message": "Data ranji berhasil diambil",
        "data": get_ranji_tree(db, story_id=story_id)
    }
