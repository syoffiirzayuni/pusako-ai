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


def test_build_ranji_fixes_reversed_parent_child_and_drops_duplicates(monkeypatch):
    story = (
        "Nama saya Nisa. Ibu saya Nuraini. "
        "Nuraini adalah anak dari Siti Rahmah. "
        "Idris adalah saudara laki-laki Nuraini."
    )
    payload = {
        "summary": "Keluarga Nisa.",
        "people": [
            {"name": "Nisa", "gender": "tidak_diketahui", "evidence": "Nama saya Nisa."},
            {"name": "Nuraini", "gender": "tidak_diketahui", "evidence": "Ibu saya Nuraini."},
            {"name": "Siti Rahmah", "gender": "tidak_diketahui", "evidence": "Nuraini adalah anak dari Siti Rahmah."},
            {"name": "Idris", "gender": "tidak_diketahui", "evidence": "Idris adalah saudara laki-laki Nuraini."},
        ],
        "relationships": [
            # Intentionally reversed parent-child direction:
            {
                "person_1": "Nuraini",
                "person_2": "Siti Rahmah",
                "relationship": "anak",
                "evidence": "Nuraini adalah anak dari Siti Rahmah."
            },
            # Duplicate parent-child in opposite order:
            {
                "person_1": "Siti Rahmah",
                "person_2": "Nuraini",
                "relationship": "anak",
                "evidence": "Nuraini adalah anak dari Siti Rahmah."
            },
            # Valid ibu -> anak:
            {
                "person_1": "Nuraini",
                "person_2": "Nisa",
                "relationship": "anak",
                "evidence": "Ibu saya Nuraini."
            },
            # Duplicate sibling in opposite order (generic vs gender-specific):
            {
                "person_1": "Nuraini",
                "person_2": "Idris",
                "relationship": "saudara",
                "evidence": "Idris adalah saudara laki-laki Nuraini."
            },
            {
                "person_1": "Idris",
                "person_2": "Nuraini",
                "relationship": "saudara_laki_laki",
                "evidence": "Idris adalah saudara laki-laki Nuraini."
            },
            # Relationship referencing a person not in people list (must be dropped):
            {
                "person_1": "Fulan",
                "person_2": "Nisa",
                "relationship": "paman",
                "evidence": "Tidak ada di cerita."
            },
        ],
    }

    monkeypatch.setattr(ranji, "request_ai", lambda _s, _n: json.dumps(payload))

    result = ranji.build_ranji(story)

    by_name = {p.name: p for p in result.people}
    assert by_name["Nuraini"].gender == "perempuan"
    assert by_name["Idris"].gender == "laki-laki"
    assert by_name["Idris"].relationship_to_user == "paman"
    # Siti Rahmah's gender is not stated explicitly, so mother_name must not be guessed.
    assert by_name["Siti Rahmah"].gender == "tidak_diketahui"
    assert by_name["Nuraini"].mother_name is None
    assert by_name["Nisa"].mother_name == "Nuraini"

    anak_pairs = [
        (r.person_1, r.person_2)
        for r in result.relationships
        if r.relationship == "anak"
    ]
    assert anak_pairs == [("Siti Rahmah", "Nuraini"), ("Nuraini", "Nisa")]

    sibling_rels = [
        r for r in result.relationships
        if "saudara" in r.relationship
    ]
    assert len(sibling_rels) == 1
    assert sibling_rels[0].relationship == "saudara_laki_laki"
    assert all(r.person_1 != "Fulan" for r in result.relationships)


def test_build_ranji_derives_paman_bibi_sepupu_from_explicit_siblings(monkeypatch):
    story = (
        "Nama saya Rina. Ibu saya Aminah. "
        "Budi adalah saudara laki-laki Aminah. "
        "Sari adalah saudara perempuan Aminah. "
        "Dodi adalah anak Budi. "
        "Lina adalah anak Sari."
    )
    payload = {
        "summary": "Keluarga Rina bersama ibu, paman, bibi, dan sepupu.",
        "people": [
            {"name": "Rina", "gender": "tidak_diketahui", "evidence": "Nama saya Rina."},
            {"name": "Aminah", "gender": "perempuan", "evidence": "Ibu saya Aminah."},
            {"name": "Budi", "gender": "tidak_diketahui", "evidence": "Budi adalah saudara laki-laki Aminah."},
            {"name": "Sari", "gender": "tidak_diketahui", "evidence": "Sari adalah saudara perempuan Aminah."},
            {"name": "Dodi", "gender": "tidak_diketahui", "evidence": "Dodi adalah anak Budi."},
            {"name": "Lina", "gender": "tidak_diketahui", "evidence": "Lina adalah anak Sari."},
        ],
        "relationships": [
            {"person_1": "Aminah", "person_2": "Rina", "relationship": "anak", "evidence": "Ibu saya Aminah."},
            {"person_1": "Budi", "person_2": "Aminah", "relationship": "saudara_laki_laki", "evidence": "Budi adalah saudara laki-laki Aminah."},
            {"person_1": "Sari", "person_2": "Aminah", "relationship": "saudara_perempuan", "evidence": "Sari adalah saudara perempuan Aminah."},
            {"person_1": "Budi", "person_2": "Dodi", "relationship": "anak", "evidence": "Dodi adalah anak Budi."},
            {"person_1": "Sari", "person_2": "Lina", "relationship": "anak", "evidence": "Lina adalah anak Sari."},
        ],
    }

    monkeypatch.setattr(ranji, "request_ai", lambda _s, _n: json.dumps(payload))

    result = ranji.build_ranji(story)

    by_name = {p.name: p for p in result.people}
    assert by_name["Budi"].gender == "laki-laki"
    assert by_name["Budi"].relationship_to_user == "paman"
    assert by_name["Sari"].gender == "perempuan"
    assert by_name["Sari"].relationship_to_user == "bibi"
    assert by_name["Dodi"].relationship_to_user == "sepupu"
    assert by_name["Dodi"].father_name == "Budi"
    assert by_name["Lina"].relationship_to_user == "sepupu"
    assert by_name["Lina"].mother_name == "Sari"


def test_build_ranji_detects_minangkabau_mamak_and_siblings_of_user(monkeypatch):
    story = (
        "Nama saya Nisa. Ibu saya Nuraini. "
        "Mamak saya Idris. "
        "Adik saya Rani adalah anak Nuraini."
    )
    payload = {
        "summary": "Keluarga Nisa dengan ibu, mamak, dan adik.",
        "people": [
            {"name": "Nisa", "gender": "tidak_diketahui", "evidence": "Nama saya Nisa."},
            {"name": "Nuraini", "gender": "tidak_diketahui", "evidence": "Ibu saya Nuraini."},
            {"name": "Idris", "gender": "tidak_diketahui", "evidence": "Mamak saya Idris."},
            {"name": "Rani", "gender": "tidak_diketahui", "evidence": "Adik saya Rani adalah anak Nuraini."},
        ],
        "relationships": [
            {"person_1": "Nuraini", "person_2": "Nisa", "relationship": "anak", "evidence": "Ibu saya Nuraini."},
            {"person_1": "Nuraini", "person_2": "Rani", "relationship": "anak", "evidence": "Adik saya Rani adalah anak Nuraini."},
        ],
    }

    monkeypatch.setattr(ranji, "request_ai", lambda _s, _n: json.dumps(payload))

    result = ranji.build_ranji(story)

    by_name = {p.name: p for p in result.people}
    assert by_name["Nuraini"].gender == "perempuan"
    assert by_name["Nuraini"].relationship_to_user == "ibu"
    assert by_name["Idris"].gender == "laki-laki"
    assert by_name["Idris"].relationship_to_user == "paman"
    assert by_name["Rani"].relationship_to_user == "saudara"
    assert by_name["Rani"].mother_name == "Nuraini"
