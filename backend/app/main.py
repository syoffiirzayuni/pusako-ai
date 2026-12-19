
from fastapi import FastAPI

from app.database import Base, engine
from app import models
from app.routers import person, ranji, asset, musyawarah, extraction

app = FastAPI(
    title="Pusako.AI Backend",
    description="Backend API untuk sistem Pusako.AI",
    version="1.0.0"
)

# Membuat tabel database
Base.metadata.create_all(bind=engine)

# Registrasi router
app.include_router(person.router)
app.include_router(ranji.router)
app.include_router(asset.router)
app.include_router(musyawarah.router)
app.include_router(extraction.router)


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
