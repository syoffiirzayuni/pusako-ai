import asyncio

import httpx
import pytest

from app.services import ranji_ai


def sample_ai_response():
    return {
        "summary": "Siti adalah ibu Rina.",
        "people": [
            {
                "name": "Siti",
                "gender": "perempuan",
                "relationship_to_user": "Ibu",
                "evidence": "Ibu saya bernama Siti."
            },
            {
                "name": "Rina",
                "gender": "tidak_diketahui",
                "relationship_to_user": "Pengguna",
                "mother_name": "Siti",
                "evidence": "Nama saya Rina."
            }
        ],
        "assets": [
            {
                "name": "Sawah keluarga",
                "asset_type": "sawah",
                "reported_owner": "Siti",
                "evidence": "Sawah keluarga itu milik Siti."
            },
            {
                "name": "Tanah pusako",
                "asset_type": "tanah pusako",
                "reported_owner": "keluarga kami",
                "evidence": "Tanah pusako itu dikelola keluarga kami."
            }
        ],
        "relationships": [
            {
                "person_1": "Siti",
                "person_2": "Rina",
                "relationship": "anak",
                "evidence": "Ibu saya bernama Siti."
            }
        ],
        "clarification_questions": [
            {
                "question": "Siapa nama ayah Rina?",
                "reason": "Nama ayah belum disebutkan."
            }
        ],
        "uncertain_points": ["Nama ayah Rina belum diketahui."]
    }


def test_normalize_ranji_response_maps_ai_contract_to_backend_schema():
    result = ranji_ai.normalize_ranji_response(sample_ai_response())

    assert result["keluarga"][0]["jenis_kelamin"] == "Perempuan"
    assert result["keluarga"][1]["jenis_kelamin"] is None
    assert result["keluarga"][1]["ibu"] == "Siti"
    assert result["keluarga"][1]["evidence"] == "Nama saya Rina."
    assert result["harta"][0]["nama_aset"] == "Sawah keluarga"
    assert result["harta"][0]["pemilik"] == "Siti"
    assert result["harta"][0]["pemilik_dilaporkan"] == "Siti"
    assert result["harta"][0]["evidence"] == "Sawah keluarga itu milik Siti."
    assert result["harta"][1]["pemilik"] is None
    assert result["harta"][1]["pemilik_dilaporkan"] == "keluarga kami"
    assert result["relationships"][0]["relationship"] == "anak"
    assert result["clarification_questions"][0]["question"] == (
        "Siapa nama ayah Rina?"
    )


def test_extract_ranji_posts_story_to_existing_ai_endpoint(monkeypatch):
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
                json=sample_ai_response(),
                request=httpx.Request("POST", url),
            )

    monkeypatch.setattr(ranji_ai, "AI_SERVICE_URL", "http://ai.test")
    monkeypatch.setattr(
        ranji_ai.httpx,
        "AsyncClient",
        lambda **_kwargs: StubClient(),
    )

    result = asyncio.run(
        ranji_ai.extract_ranji(
            "Cerita keluarga Rina dan ibunya Siti. "
            "Sawah keluarga itu milik Siti."
        )
    )

    assert requests == [(
        "http://ai.test/api/v1/ranji",
        {
            "story": (
                "Cerita keluarga Rina dan ibunya Siti. "
                "Sawah keluarga itu milik Siti."
            )
        },
    )]
    assert result["relationships"][0]["person_1"] == "Siti"


def test_extract_ranji_surfaces_ai_service_errors(monkeypatch):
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
        ranji_ai.httpx,
        "AsyncClient",
        lambda **_kwargs: StubClient(),
    )

    with pytest.raises(RuntimeError, match="AI Service gagal \\(HTTP 503\\)"):
        asyncio.run(ranji_ai.extract_ranji("Cerita keluarga Rina valid."))


def test_extract_ranji_rejects_short_story_before_network_call():
    with pytest.raises(ValueError, match="Cerita minimal 10 karakter"):
        asyncio.run(ranji_ai.extract_ranji(" pendek "))
