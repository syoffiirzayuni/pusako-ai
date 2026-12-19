
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.crud.ranji import get_ranji_tree


router = APIRouter(
    prefix="/ranji",
    tags=["Ranji"]
)


@router.get("/tree")
def get_tree(db: Session = Depends(get_db)):
    return {
        "success": True,
        "message": "Data ranji berhasil diambil",
        "data": get_ranji_tree(db)
    }
