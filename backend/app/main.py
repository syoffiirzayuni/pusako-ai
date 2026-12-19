
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app import models
from app.routers import (
    person,
    ranji,
    asset,
    musyawarah,
    extraction,
    family_relationship,
    ai,
    kamus
)

app = FastAPI(
    title="Pusako.AI Backend",
    description="Backend API untuk sistem Pusako.AI",
    version="1.0.0"
)

# Konfigurasi CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Membuat tabel jika AUTO_CREATE_TABLES diaktifkan
if os.getenv("AUTO_CREATE_TABLES", "false").strip().lower() in {
    "1",
    "true",
    "yes",
    "on"
}:
    Base.metadata.create_all(bind=engine)

# Registrasi router
app.include_router(person.router)
app.include_router(ranji.router)
app.include_router(asset.router)
app.include_router(musyawarah.router)
app.include_router(extraction.router)
app.include_router(family_relationship.router)
app.include_router(ai.router)
app.include_router(kamus.router)
app.include_router(kamus.references_router)


@app.get("/")
def root():
    return {
        "success": True,
        "message": "Pusako.AI Backend is running"
    }


@app.get("/health")
def health_check():
    return {
        "success": True,
        "status": "healthy",
        "service": "pusako-ai-backend"
    }
