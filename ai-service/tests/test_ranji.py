import json

import pytest

from app.schemas_ranji import RanjiExtractionRequest, RanjiExtractionResponse
from app.services import ranji


def test_ranji_request_trims_story_and_rejects_short_input():
    request = RanjiExtractionRequest(story="  Cerita keluarga Rina.  ")

    assert request.story == "Cerita keluarga Rina."
    with pytest.raises(ValueError, match="minimal 10 karakter"):
        RanjiExtractionRequest(story="   pendek   ")


def test_build_ranji_returns_validated_family_and_asset_data(monkeypatch):
    payload = {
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
                "name": "Harta pusaka keluarga",
                "asset_type": "harta pusaka",
                "reported_owner": None,
                "evidence": "Ada harta pusaka keluarga."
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

    calls = []

    def fake_request_ai(story, num_predict):
        calls.append((story, num_predict))
        return json.dumps(payload)

    monkeypatch.setattr(ranji, "request_ai", fake_request_ai)

    result = ranji.build_ranji(
        "Ibu saya bernama Siti. Nama saya Rina. "
        "Sawah keluarga itu milik Siti. Ada harta pusaka keluarga."
    )

    assert calls == [(
        "Ibu saya bernama Siti. Nama saya Rina. "
        "Sawah keluarga itu milik Siti. Ada harta pusaka keluarga.",
        2048
    )]
    assert isinstance(result, RanjiExtractionResponse)
    assert result.people[0].relationship_to_user == "ibu"
    assert result.people[1].mother_name == "Siti"
    assert result.people[1].relationship_to_user == "Pengguna"
    assert result.assets[0].name == "Sawah keluarga"
    assert result.assets[0].reported_owner == "Siti"
    assert result.assets[0].evidence == "Sawah keluarga itu milik Siti."
    assert result.assets[1].reported_owner is None
    assert result.relationships[0].evidence == "Ibu saya bernama Siti."
    assert result.clarification_questions[0].question == (
        "Siapa nama ayah Rina?"
    )


def test_filter_clarification_questions_requires_a_matching_important_uncertainty():
    result = RanjiExtractionResponse(
        summary="Siti adalah ibu Rina.",
        clarification_questions=[
            {
                "question": "Apakah Siti ibu atau nenek Rina?",
                "reason": "Hubungan Siti dengan Rina bertentangan dalam cerita.",
            },
            {
                "question": "Siapa pemilik sawah?",
                "reason": "Nama pemilik sawah belum disebutkan.",
            },
        ],
        uncertain_points=["Hubungan Siti dengan Rina bertentangan."],
    )

    filtered = ranji.filter_clarification_questions(result)

    assert [item.question for item in filtered.clarification_questions] == [
        "Apakah Siti ibu atau nenek Rina?"
    ]


def test_filter_clarification_questions_drops_all_questions_when_story_is_clear():
    result = RanjiExtractionResponse(
        summary="Siti adalah ibu Rina.",
        clarification_questions=[
            {
                "question": "Siapa nama ibu Rina?",
                "reason": "Nama ibu perlu diklarifikasi.",
            },
        ],
        uncertain_points=[],
    )

    filtered = ranji.filter_clarification_questions(result)

    assert filtered.clarification_questions == []


def test_validate_and_correct_recovers_explicit_assets_without_guessing_owner():
    story = (
        "Sawah keluarga kami dimiliki Siti. "
        "Siti mengelola tanah pusaka kaum."
    )
    result = RanjiExtractionResponse(summary="Cerita tentang keluarga dan aset.")

    corrected = ranji.validate_and_correct(result, story)

    assert [asset.name for asset in corrected.assets] == [
        "Sawah keluarga kami",
        "tanah pusaka kaum",
    ]
    assert corrected.assets[0].reported_owner == "Siti"
    assert corrected.assets[0].evidence == "Sawah keluarga kami dimiliki Siti."
    assert corrected.assets[1].reported_owner is None
    assert corrected.assets[1].evidence == "Siti mengelola tanah pusaka kaum."


def test_build_ranji_retries_invalid_structured_output_once(monkeypatch):
    valid_payload = {
        "summary": "Nama saya Rina.",
        "people": [
            {
                "name": "Rina",
                "gender": "tidak_diketahui",
                "evidence": "Nama saya Rina."
            }
        ]
    }
    responses = iter(["not JSON", json.dumps(valid_payload)])
    calls = []

    def fake_request_ai(story, num_predict):
        calls.append(num_predict)
        return next(responses)

    monkeypatch.setattr(ranji, "request_ai", fake_request_ai)

    result = ranji.build_ranji("Nama saya Rina.")

    assert calls == [2048, 4096]
    assert result.people[0].name == "Rina"


def test_build_ranji_surfaces_ollama_connection_errors(monkeypatch):
    import requests

    def fail_request(_story, _num_predict):
        raise requests.exceptions.ConnectionError("offline")

    monkeypatch.setattr(ranji, "request_ai", fail_request)

    with pytest.raises(RuntimeError, match="Tidak dapat terhubung ke Ollama"):
        ranji.build_ranji("Cerita keluarga yang valid.")
