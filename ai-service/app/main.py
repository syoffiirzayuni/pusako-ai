from fastapi import FastAPI, HTTPException

from app.schemas import ExtractionRequest, ExtractionResponse
from app.services.extraction import extract_story

from app.schemas_ranji import (
    RanjiExtractionRequest,
    RanjiExtractionResponse
)
from app.services.ranji import build_ranji
from app.schemas_classification import (
    ClassificationRequest,
    ClassificationResponse,
)
from app.services.classification import classify_asset
from app.schemas_assistant import AssistantRequest, AssistantResponse
from app.services.assistant import answer_literacy_question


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

@app.post(
    "/api/v1/ranji",
    response_model=RanjiExtractionResponse
)
def create_ranji(request: RanjiExtractionRequest):
    try:
        result = build_ranji(request.story)
        return result

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error)
        )


@app.post(
    "/api/v1/classification",
    response_model=ClassificationResponse,
)
def classification(request: ClassificationRequest):
    try:
        return classify_asset(request.story)
    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error),
        )


@app.post(
    "/api/v1/assistant",
    response_model=AssistantResponse,
)
def assistant(request: AssistantRequest):
    try:
        return answer_literacy_question(request.question)
    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error),
        )
