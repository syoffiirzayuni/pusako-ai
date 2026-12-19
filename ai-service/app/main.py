from fastapi import FastAPI, HTTPException

from app.schemas import ExtractionRequest, ExtractionResponse
from app.services.extraction import extract_story


app = FastAPI(
    title="PUSAKO.AI - AI Service",
    description="Layanan AI untuk ekstraksi cerita dan analisis informasi harta pusako Minangkabau.",
    version="1.0.0"
)


@app.get("/")
def home():
    return {
        "message": "PUSAKO.AI AI Service is running",
        "status": "success"
    }


@app.get("/health")
def health_check():
    return {
        "service": "AI Service",
        "status": "healthy"
    }


@app.post(
    "/api/v1/extraction",
    response_model=ExtractionResponse
)
def extraction(request: ExtractionRequest):
    try:
        result = extract_story(request.story)
        return result

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error)
        )
