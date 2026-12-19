from fastapi import APIRouter, HTTPException, status

from app.schemas.extraction import AIExtractionRequest, ExtractionResult
from app.services.ollama import extract_family_data


router = APIRouter(
    prefix="/ai",
    tags=["AI"]
)


@router.post(
    "/extract",
    response_model=ExtractionResult
)
async def extract(request: AIExtractionRequest):
    try:
        return await extract_family_data(request.cerita)
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gagal melakukan ekstraksi AI: {error}"
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error)
        ) from error
