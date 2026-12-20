import os
from typing import Any

import httpx
from pydantic import ValidationError

from app.schemas.ai import AssistantResponse, ClassificationResponse


AI_SERVICE_URL = os.getenv(
    "AI_SERVICE_URL",
    "http://127.0.0.1:8081",
).rstrip("/")
AI_SERVICE_TIMEOUT_SECONDS = float(
    os.getenv("AI_SERVICE_TIMEOUT_SECONDS", "620")
)


async def _post_to_ai_service(
    endpoint: str,
    body: dict[str, Any],
) -> Any:
    timeout = httpx.Timeout(
        AI_SERVICE_TIMEOUT_SECONDS,
        connect=10.0,
        write=30.0,
        pool=10.0,
    )

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                f"{AI_SERVICE_URL}{endpoint}",
                json=body,
            )
            response.raise_for_status()
    except httpx.TimeoutException as error:
        raise RuntimeError(
            "AI Service melewati batas waktu pemrosesan."
        ) from error
    except httpx.HTTPStatusError as error:
        try:
            response_body = error.response.json()
        except ValueError:
            response_body = None

        detail = (
            response_body.get("detail")
            if isinstance(response_body, dict)
            else None
        )
        message = (
            detail
            if isinstance(detail, str)
            else error.response.reason_phrase
        )
        raise RuntimeError(
            f"AI Service gagal (HTTP {error.response.status_code}): {message}"
        ) from error
    except httpx.RequestError as error:
        raise RuntimeError(
            "Backend tidak dapat menghubungi AI Service."
        ) from error

    try:
        return response.json()
    except ValueError as error:
        raise RuntimeError(
            "AI Service mengembalikan JSON yang tidak valid."
        ) from error


async def classify_asset(story: str) -> dict[str, Any]:
    cleaned_story = story.strip()
    if len(cleaned_story) < 10:
        raise ValueError("Cerita aset minimal 10 karakter.")

    payload = await _post_to_ai_service(
        "/api/v1/classification",
        {"story": cleaned_story},
    )

    try:
        return ClassificationResponse.model_validate(payload).model_dump(
            mode="json"
        )
    except ValidationError as error:
        raise RuntimeError(
            f"AI Service mengembalikan hasil klasifikasi yang tidak valid: {error}"
        ) from error


async def ask_assistant(question: str) -> dict[str, Any]:
    cleaned_question = question.strip()
    if len(cleaned_question) < 3:
        raise ValueError("Pertanyaan minimal 3 karakter.")

    payload = await _post_to_ai_service(
        "/api/v1/assistant",
        {"question": cleaned_question},
    )

    try:
        return AssistantResponse.model_validate(payload).model_dump(
            mode="json"
        )
    except ValidationError as error:
        raise RuntimeError(
            f"AI Service mengembalikan hasil asisten yang tidak valid: {error}"
        ) from error
