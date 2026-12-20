import asyncio

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import harato_ai


def sample_classification_response():
    return {
        "classification": "belum_dapat_ditentukan",
        "summary": "Bukti belum cukup untuk menetapkan klasifikasi aset.",
        "asset_facts": [
            {
                "fact": "Nama/jenis aset yang disebut: sawah pusako",
                "user_evidence": "Sawah pusako ini dikelola keluarga kami.",
            }
        ],
        "fulfilled_conditions": [],
        "unfulfilled_conditions": [],
        "unknown_conditions": [
            {
                "condition": "Asal-usul pewarisan turun-temurun belum jelas",
                "explanation": "Cerita belum menjelaskan generasi asal aset.",
                "user_evidence": [],
                "source_evidence": [
                    {
                        "chunk_id": "T1-01-c1",
                        "quote": "Harta pusako tinggi diwariskan turun-temurun.",
                    }
                ],
            }
        ],
        "reasoning": "Bukti yang tersedia belum lengkap.",
        "sources": [
            {
                "chunk_id": "T1-01-c1",
                "source_code": "T1-01",
                "source_filename": "T1-01_Rahmi_Murniwati_2023.pdf",
                "page_number": 3,
                "block_type": "page",
                "block_index": 3,
                "supporting_quote": "Harta pusako tinggi diwariskan turun-temurun.",
                "scope": "Umum Minangkabau",
                "scope_limitation": "Periksa ketentuan adat setempat.",
            }
        ],
        "clarification_questions": [
            {
                "question": "Dari siapa sawah ini awalnya diperoleh?",
                "reason": "Asal-usul diperlukan untuk klasifikasi.",
            }
        ],
        "insufficient_evidence": True,
    }


def sample_assistant_response():
    return {
        "answer": "Pusako tinggi adalah harta kaum yang diwariskan turun-temurun.",
        "sources": [
            {
                "chunk_id": "T1-01-c2",
                "source_code": "T1-01",
                "source_filename": "T1-01_Rahmi_Murniwati_2023.pdf",
                "page_number": 4,
                "block_type": "page",
                "block_index": 4,
                "supporting_quote": "Pusako tinggi adalah harta milik bersama kaum.",
            }
        ],
        "needs_clarification": False,
        "clarifying_questions": [],
        "insufficient_context": False,
    }


def test_classify_asset_posts_story_to_existing_ai_endpoint(monkeypatch):
    requests = []

    class StubClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, url, json):
            requests.append((url, json))
            return httpx.Response(
                200,
                json=sample_classification_response(),
                request=httpx.Request("POST", url),
            )

    monkeypatch.setattr(harato_ai, "AI_SERVICE_URL", "http://ai.test")
    monkeypatch.setattr(
        harato_ai.httpx,
        "AsyncClient",
        lambda **_kwargs: StubClient(),
    )

    result = asyncio.run(
        harato_ai.classify_asset("Sawah pusako ini dikelola keluarga kami.")
    )

    assert requests == [(
        "http://ai.test/api/v1/classification",
        {"story": "Sawah pusako ini dikelola keluarga kami."},
    )]
    assert result["classification"] == "belum_dapat_ditentukan"
    assert result["sources"][0]["source_code"] == "T1-01"


def test_classify_asset_surfaces_ai_service_errors(monkeypatch):
    class StubClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, url, json):
            return httpx.Response(
                503,
                json={"detail": "Ollama tidak tersedia"},
                request=httpx.Request("POST", url),
            )

    monkeypatch.setattr(
        harato_ai.httpx,
        "AsyncClient",
        lambda **_kwargs: StubClient(),
    )

    with pytest.raises(RuntimeError, match="AI Service gagal \\(HTTP 503\\)"):
        asyncio.run(harato_ai.classify_asset("Cerita aset keluarga yang valid."))


def test_classify_asset_rejects_invalid_response_schema(monkeypatch):
    class StubClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, url, json):
            return httpx.Response(
                200,
                json={"classification": "invalid_value"},
                request=httpx.Request("POST", url),
            )

    monkeypatch.setattr(
        harato_ai.httpx,
        "AsyncClient",
        lambda **_kwargs: StubClient(),
    )

    with pytest.raises(RuntimeError, match="hasil klasifikasi yang tidak valid"):
        asyncio.run(harato_ai.classify_asset("Cerita aset keluarga yang valid."))


def test_classify_asset_rejects_short_story_before_network_call():
    with pytest.raises(ValueError, match="Cerita aset minimal 10 karakter"):
        asyncio.run(harato_ai.classify_asset(" pendek "))


def test_ask_assistant_posts_question_to_existing_ai_endpoint(monkeypatch):
    requests = []

    class StubClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, url, json):
            requests.append((url, json))
            return httpx.Response(
                200,
                json=sample_assistant_response(),
                request=httpx.Request("POST", url),
            )

    monkeypatch.setattr(harato_ai, "AI_SERVICE_URL", "http://ai.test")
    monkeypatch.setattr(
        harato_ai.httpx,
        "AsyncClient",
        lambda **_kwargs: StubClient(),
    )

    result = asyncio.run(
        harato_ai.ask_assistant("Apa itu pusako tinggi?")
    )

    assert requests == [(
        "http://ai.test/api/v1/assistant",
        {"question": "Apa itu pusako tinggi?"},
    )]
    assert result["insufficient_context"] is False
    assert result["sources"][0]["source_code"] == "T1-01"


def test_ask_assistant_surfaces_ai_service_errors(monkeypatch):
    class StubClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, url, json):
            return httpx.Response(
                503,
                json={"detail": "Knowledge base gagal diakses"},
                request=httpx.Request("POST", url),
            )

    monkeypatch.setattr(
        harato_ai.httpx,
        "AsyncClient",
        lambda **_kwargs: StubClient(),
    )

    with pytest.raises(RuntimeError, match="AI Service gagal \\(HTTP 503\\)"):
        asyncio.run(harato_ai.ask_assistant("Apa itu pusako tinggi?"))


def test_ask_assistant_rejects_short_question_before_network_call():
    with pytest.raises(ValueError, match="Pertanyaan minimal 3 karakter"):
        asyncio.run(harato_ai.ask_assistant("  hi "))


def test_ai_classification_route_success_validation_and_error(monkeypatch):
    client = TestClient(app)

    async def fake_classify(story):
        assert story == "Sawah ini milik kaum kami sejak nenek."
        return sample_classification_response()

    monkeypatch.setattr("app.routers.ai.classify_asset", fake_classify)

    ok_response = client.post(
        "/ai/classification",
        json={"story": "  Sawah ini milik kaum kami sejak nenek.  "},
    )
    assert ok_response.status_code == 200
    assert ok_response.json()["classification"] == "belum_dapat_ditentukan"

    bad_response = client.post("/ai/classification", json={"story": "   pendek  "})
    assert bad_response.status_code == 422

    async def failing_classify(_story):
        raise RuntimeError("AI Service tidak dapat dihubungi")

    monkeypatch.setattr("app.routers.ai.classify_asset", failing_classify)
    err_response = client.post(
        "/ai/classification",
        json={"story": "Sawah ini milik kaum kami sejak nenek."},
    )
    assert err_response.status_code == 502
    assert "AI Service tidak dapat dihubungi" in err_response.json()["detail"]


def test_ai_assistant_route_success_validation_and_error(monkeypatch):
    client = TestClient(app)

    async def fake_ask(question):
        assert question == "Apa itu pusako tinggi?"
        return sample_assistant_response()

    monkeypatch.setattr("app.routers.ai.ask_assistant", fake_ask)

    ok_response = client.post(
        "/ai/assistant",
        json={"question": "  Apa itu pusako tinggi?  "},
    )
    assert ok_response.status_code == 200
    assert ok_response.json()["insufficient_context"] is False

    bad_response = client.post("/ai/assistant", json={"question": "  "})
    assert bad_response.status_code == 422

    async def failing_ask(_question):
        raise RuntimeError("Ollama timeout")

    monkeypatch.setattr("app.routers.ai.ask_assistant", failing_ask)
    err_response = client.post(
        "/ai/assistant",
        json={"question": "Apa itu pusako tinggi?"},
    )
    assert err_response.status_code == 502
    assert "Ollama timeout" in err_response.json()["detail"]
