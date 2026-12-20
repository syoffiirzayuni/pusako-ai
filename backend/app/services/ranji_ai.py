import os
from typing import Any

import httpx
from pydantic import ValidationError

from app.schemas.extraction import ExtractionResult


AI_SERVICE_URL = os.getenv(
    "AI_SERVICE_URL",
    "http://127.0.0.1:8081",
).rstrip("/")
AI_SERVICE_TIMEOUT_SECONDS = float(
    os.getenv("AI_SERVICE_TIMEOUT_SECONDS", "620")
)


def normalize_ranji_response(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("Respons AI Service harus berupa object JSON.")

    people = payload.get("people", [])
    assets = payload.get("assets", [])
    relationships = payload.get("relationships", [])
    clarification_questions = payload.get("clarification_questions", [])
    uncertain_points = payload.get("uncertain_points", [])

    for field_name, value in (
        ("people", people),
        ("assets", assets),
        ("relationships", relationships),
        ("clarification_questions", clarification_questions),
        ("uncertain_points", uncertain_points),
    ):
        if not isinstance(value, list):
            raise ValueError(f"Field {field_name} dari AI Service harus berupa array.")

    gender_values = {
        "laki-laki": "Laki-laki",
        "perempuan": "Perempuan",
        "tidak_diketahui": None,
    }

    keluarga = []
    for person in people:
        if not isinstance(person, dict):
            raise ValueError("Setiap anggota keluarga harus berupa object.")

        gender = person.get("gender", "tidak_diketahui")
        if not isinstance(gender, str) or gender.lower() not in gender_values:
            raise ValueError("Gender anggota keluarga dari AI Service tidak valid.")

        keluarga.append({
            "nama": person.get("name"),
            "jenis_kelamin": gender_values[gender.lower()],
            "hubungan": person.get("relationship_to_user"),
            "ibu": person.get("mother_name"),
            "ayah": person.get("father_name"),
            "evidence": person.get("evidence"),
        })

    harta = []
    known_people = {
        person["nama"].strip().casefold()
        for person in keluarga
        if isinstance(person.get("nama"), str)
    }
    for asset in assets:
        if not isinstance(asset, dict):
            raise ValueError("Setiap aset harus berupa object.")

        reported_owner = asset.get("reported_owner")
        if reported_owner is not None and not isinstance(reported_owner, str):
            raise ValueError("Pemilik aset dari AI Service harus berupa string.")
        reported_owner = reported_owner.strip() if reported_owner else None

        harta.append({
            "nama_aset": asset.get("name"),
            "jenis_aset": asset.get("asset_type"),
            "pemilik": (
                reported_owner
                if reported_owner
                and reported_owner.casefold() in known_people
                else None
            ),
            "pemilik_dilaporkan": reported_owner,
            "evidence": asset.get("evidence"),
        })

    result = {
        "keluarga": keluarga,
        "harta": harta,
        "summary": payload.get("summary"),
        "relationships": relationships,
        "reported_facts": [],
        "clarification_questions": clarification_questions,
        "uncertain_points": uncertain_points,
        "ai_response": payload,
    }

    try:
        return ExtractionResult.model_validate(result).model_dump(mode="json")
    except ValidationError as error:
        raise ValueError(
            f"Respons Ranji AI Service tidak sesuai kontrak: {error}"
        ) from error


async def extract_ranji(cerita: str) -> dict[str, Any]:
    story = cerita.strip()
    if len(story) < 10:
        raise ValueError("Cerita minimal 10 karakter.")

    timeout = httpx.Timeout(
        AI_SERVICE_TIMEOUT_SECONDS,
        connect=10.0,
        write=30.0,
        pool=10.0,
    )

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                f"{AI_SERVICE_URL}/api/v1/ranji",
                json={"story": story},
            )
            response.raise_for_status()
    except httpx.TimeoutException as error:
        raise RuntimeError("AI Service melewati batas waktu pemrosesan.") from error
    except httpx.HTTPStatusError as error:
        try:
            body = error.response.json()
        except ValueError:
            body = None

        detail = body.get("detail") if isinstance(body, dict) else None
        message = detail if isinstance(detail, str) else error.response.reason_phrase
        raise RuntimeError(
            f"AI Service gagal (HTTP {error.response.status_code}): {message}"
        ) from error
    except httpx.RequestError as error:
        raise RuntimeError(
            "Backend tidak dapat menghubungi AI Service."
        ) from error

    try:
        payload = response.json()
    except ValueError as error:
        raise RuntimeError("AI Service mengembalikan JSON yang tidak valid.") from error

    try:
        return normalize_ranji_response(payload)
    except (ValidationError, ValueError) as error:
        raise RuntimeError(
            f"AI Service mengembalikan hasil Ranji yang tidak valid: {error}"
        ) from error
